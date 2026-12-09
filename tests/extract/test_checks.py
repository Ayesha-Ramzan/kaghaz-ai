import glob
import json
import logging
from decimal import Decimal

import pytest
from bills import CONSISTENT, consistent_bill, make_bill

from kaghaz.checks import MONEY_TOLERANCE, SURCHARGE_MAX_PCT, Finding, run_checks
from kaghaz.checks.electricity import COMPONENTS
from kaghaz.schemas import ElectricityBill


def by_code(bill):
    return {f.code: f for f in run_checks(bill)}


def test_a_consistent_bill_is_all_ok():
    findings = by_code(consistent_bill())
    assert set(findings) == {"units_match", "components_sum", "late_surcharge"}  # zero arrears: none
    assert {f.status for f in findings.values()} == {"ok"}


def test_findings_are_deterministic():
    bill = consistent_bill(gst="9999")
    assert run_checks(bill) == run_checks(bill)


# --- units ---


def test_units_match_shows_the_arithmetic():
    f = by_code(consistent_bill())["units_match"]
    assert f.evidence.arithmetic == "510 = 6816 - 6306"
    assert {i.field for i in f.evidence.items} == {"units", "previous_reading", "present_reading"}


def test_units_mismatch_is_flagged():
    f = by_code(consistent_bill(units="520"))["units_match"]
    assert (f.status, f.severity, f.confidence) == ("flagged", "warning", "medium")
    assert "520" in f.evidence.arithmetic and "510" in f.evidence.arithmetic


def test_units_that_are_a_multiple_of_the_difference_are_unsure():
    f = by_code(consistent_bill(units="1020"))["units_match"]  # multiplying-factor meter
    assert f.status == "unsure"


def test_a_small_reading_difference_does_not_hide_overbilling():
    # 100 -> 101 with 123 units: 123 is a multiple of 1, but not a multiplying factor.
    f = by_code(consistent_bill(previous_reading="100", present_reading="101", units="123"))[
        "units_match"
    ]
    assert f.status == "flagged"


def test_zero_units_with_equal_readings_are_ok_but_not_high_confidence():
    f = by_code(consistent_bill(previous_reading="100", present_reading="100", units="0"))[
        "units_match"
    ]
    assert (f.status, f.confidence) == ("ok", "medium")


def test_readings_going_backwards_are_unsure():
    f = by_code(consistent_bill(previous_reading="99990", present_reading="120", units="130"))[
        "units_match"
    ]
    assert f.status == "unsure"


@pytest.mark.parametrize("missing", ["units", "previous_reading", "present_reading"])
def test_units_unsure_when_an_input_is_missing(missing):
    f = by_code(consistent_bill(**{missing: None}))["units_match"]
    assert f.status == "unsure"
    assert f.evidence.missing_fields == [missing]


# --- components ---


def test_components_sum_with_negative_fpa_and_arrears():
    bill = consistent_bill(
        fpa="-235.28", arrears="100.00", amount_within_due_date="16562.71"
    )  # 13923.00 - 235.28 + 2506.14 + 208.85 + 35 + 25 + 100
    assert by_code(bill)["components_sum"].status == "ok"


def test_components_mismatch_is_flagged_with_the_difference():
    f = by_code(consistent_bill(amount_within_due_date="19284.09"))["components_sum"]
    assert (f.status, f.severity, f.confidence) == ("flagged", "problem", "high")
    assert "1000.00 more" in f.evidence.arithmetic


def test_components_charged_less_is_flagged_too():
    f = by_code(consistent_bill(amount_within_due_date="17284.09"))["components_sum"]
    assert f.status == "flagged"
    assert "1000.00 less" in f.evidence.arithmetic


@pytest.mark.parametrize(
    ("total", "status"),
    [
        ("18285.09", "ok"),  # exactly one rupee over: rounding
        ("18283.09", "ok"),  # exactly one rupee under
        ("18285.10", "flagged"),  # just over the tolerance
        ("18283.08", "flagged"),
    ],
)
def test_rounding_tolerance_edge(total, status):
    assert MONEY_TOLERANCE == Decimal(1)
    assert by_code(consistent_bill(amount_within_due_date=total))["components_sum"].status == status


@pytest.mark.parametrize("missing", [*COMPONENTS, "amount_within_due_date"])
def test_components_unsure_when_any_input_is_missing(missing):
    f = by_code(consistent_bill(**{missing: None}))["components_sum"]
    assert f.status == "unsure"
    assert f.evidence.missing_fields == [missing]


def test_a_missing_component_cannot_make_the_sum_ok_or_flagged():
    # Total matches the readable charges only because the missing one is zero or
    # offset; either way the check must not claim to know.
    f = by_code(consistent_bill(meter_rent=None, amount_within_due_date="18259.09"))["components_sum"]
    assert f.status == "unsure"
    assert "a gap of" in f.evidence.arithmetic


def test_an_unreadable_value_with_evidence_counts_as_missing():
    data = {n: {"missing_reason": "x"} for n in ElectricityBill.model_fields}
    data["energy_charges"] = {
        "evidence": {"page": 1, "quote": "energy soon"},
        "missing_reason": "not in a recognised format",
    }
    assert by_code(ElectricityBill.model_validate(data))["components_sum"].status == "unsure"


def test_an_all_zero_bill_is_not_ok():
    zeros = {k: "0" for k in CONSISTENT}
    findings = by_code(consistent_bill(**zeros))
    assert findings["components_sum"].status == "unsure"
    assert findings["late_surcharge"].status == "unsure"


# --- surcharge ---


def test_surcharge_in_band_is_ok_and_shows_the_implied_rate():
    f = by_code(consistent_bill())["late_surcharge"]
    assert (f.status, f.confidence) == ("ok", "medium")
    assert "10.00%" in f.evidence.arithmetic


@pytest.mark.parametrize(
    ("after", "confidence"),
    [
        ("18284.09", "medium"),  # zero surcharge
        ("18000.00", "medium"),  # negative
        ("23000.00", "low"),  # ~25.8%: above the band
    ],
)
def test_implausible_surcharge_is_flagged(after, confidence):
    f = by_code(consistent_bill(amount_after_due_date=after))["late_surcharge"]
    assert (f.status, f.confidence) == ("flagged", confidence)
    assert "%" in f.evidence.arithmetic


def test_surcharge_band_edge():
    assert SURCHARGE_MAX_PCT == Decimal(25)
    # Exactly 25%: inside the band. 18284.09 * 1.25 = 22855.1125
    inside = by_code(consistent_bill(amount_after_due_date="22855.11"))["late_surcharge"]
    # 25.0049%: shown as "25.00%" but over the band, so the exact rate must decide.
    outside = by_code(consistent_bill(amount_after_due_date="22856.00"))["late_surcharge"]
    assert inside.status == "ok"
    assert outside.status == "flagged"
    assert "25.00%" in outside.evidence.arithmetic


@pytest.mark.parametrize("missing", ["amount_within_due_date", "amount_after_due_date"])
def test_surcharge_unsure_when_an_amount_is_missing(missing):
    f = by_code(consistent_bill(**{missing: None}))["late_surcharge"]
    assert f.status == "unsure"
    assert f.evidence.missing_fields == [missing]


@pytest.mark.parametrize("within", ["0", "-50.00"])
def test_surcharge_unsure_when_no_rate_can_be_worked_out(within):
    f = by_code(consistent_bill(amount_within_due_date=within))["late_surcharge"]
    assert f.status == "unsure"


# --- arrears ---


def test_arrears_are_explained():
    f = by_code(consistent_bill(arrears="2856.62"))["arrears_present"]
    assert (f.status, f.severity, f.confidence) == ("flagged", "info", "high")
    assert "unpaid balance" in f.title
    assert "included in the amount payable" in f.evidence.arithmetic


def test_credit_arrears_are_described_as_a_credit():
    assert "credit" in by_code(consistent_bill(arrears="-120.00"))["arrears_present"].title


def test_missing_arrears_are_unsure():
    f = by_code(consistent_bill(arrears=None))["arrears_present"]
    assert f.status == "unsure"
    assert f.evidence.missing_fields == ["arrears"]


# --- whole bill ---


def test_a_bill_with_every_field_missing_is_only_unsure():
    findings = run_checks(make_bill())
    assert {f.code for f in findings} == {
        "units_match", "components_sum", "late_surcharge", "arrears_present"
    }
    assert {f.status for f in findings} == {"unsure"}
    assert all(f.severity == "info" for f in findings)


def test_findings_serialise_to_json_with_money_as_strings():
    findings = run_checks(consistent_bill(arrears="12.50", gst="1"))
    text = json.dumps([f.model_dump(mode="json") for f in findings])
    assert Finding.model_validate_json(json.dumps(findings[0].model_dump(mode="json"))) == findings[0]
    assert '"18284.09"' in text
    assert all(isinstance(i.value, str) for f in findings for i in f.evidence.items)


def test_nothing_is_logged(caplog):
    caplog.set_level(logging.DEBUG)
    run_checks(consistent_bill(gst="9999", arrears="5"))
    assert caplog.text == ""


def label_bills():
    for path in sorted(glob.glob("evals/data/synthetic-*.json")):
        with open(path) as handle:
            fields = json.load(handle)["fields"]
        yield path, make_bill(**{k: v for k, v in fields.items() if k in CONSISTENT})


def test_the_ten_synthetic_labels_have_no_flagged_check():
    bills = list(label_bills())
    assert len(bills) == 10
    for path, bill in bills:
        flagged = [(f.code, f.evidence.arithmetic) for f in run_checks(bill) if f.status == "flagged"]
        # arrears_present is an explanation (info), not a wrong charge
        flagged = [f for f in flagged if f[0] != "arrears_present"]
        assert flagged == [], path
