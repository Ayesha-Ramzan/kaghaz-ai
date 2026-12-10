import json
from decimal import Decimal

import pytest
from bills import NOT_PRINTED, consistent_bill
from conftest import PRINTED, FakeClient, reply
from pdfs import image_bytes
from pydantic import ValidationError

from kaghaz.checks import compare_with_previous, run_checks
from kaghaz.extract import DocumentType, NoFieldsRead, extract_document
from kaghaz.extract.gas import PROMPT, WireGasBill
from kaghaz.schemas.gas import GAS_NOT_PRINTABLE_OK, GasBill

# A consistent synthetic bill.
GAS = {
    "company": "SNGPL",
    "consumer_number": "TEST-0000001",
    "billing_month": "JAN 26",
    "issue_date": "05 JAN 26",
    "due_date": "20 JAN 26",
    "previous_reading": "1000",
    "present_reading": "1050",
    "energy_mmbtu": "2.5",
    "gross_calorific_value": "980",
    "gas_charges": "3000.00",
    "fixed_charges": "400.00",
    "gst": "612.00",
    "meter_rent": "40.00",
    "arrears": "0",
    "late_payment_surcharge": "405.20",
    "amount_within_due_date": "4052.00",
    "amount_after_due_date": "4457.20",
}


def gas_bill(**overrides):
    values = {**GAS, **overrides}
    data = {}
    for name in GasBill.model_fields:
        value = values[name]
        if value == NOT_PRINTED:
            data[name] = {"not_printed": True}
        elif value is None:
            data[name] = {"missing_reason": "not read"}
        else:
            data[name] = {"value": value, "evidence": {"page": 1, "quote": f"{name} {value}"}}
    return GasBill.model_validate(data)


def gas_wire():
    return {
        name: {"value": value, "page": 1, "quote": f"{name}: {value}", "missing_reason": "",
               "not_printed": False}
        for name, value in GAS.items()
    }


def absent():
    return {"value": "", "page": 0, "quote": "", "missing_reason": "", "not_printed": True}


def extract(wire, **kwargs):
    client = FakeClient(reply(json.dumps(wire)))
    result = extract_document(
        image_bytes("PNG"), "image/png", "ocr", client=client, document_type="gas_bill", **kwargs
    )
    return result, client


def by_code(bill):
    return {f.code: f for f in run_checks(bill)}


# --- schema ---


def test_schema_has_every_listed_field():
    assert set(GAS) == set(GasBill.model_fields)


@pytest.mark.parametrize("name", sorted(GAS_NOT_PRINTABLE_OK))
def test_optional_lines_may_be_not_printed(name):
    assert getattr(gas_bill(**{name: NOT_PRINTED}), name).not_printed


@pytest.mark.parametrize("name", sorted(set(GAS) - GAS_NOT_PRINTABLE_OK))
def test_required_fields_reject_not_printed(name):
    with pytest.raises(ValidationError):
        gas_bill(**{name: NOT_PRINTED})


def test_a_stored_gas_bill_loads_back():
    bill = gas_bill(meter_rent=NOT_PRINTED)
    assert GasBill.model_validate(json.loads(json.dumps(bill.model_dump(mode="json")))) == bill


# --- extraction ---


def test_gas_wire_to_bill():
    wire = gas_wire()
    wire["meter_rent"] = absent()
    result, client = extract(wire)
    bill = result.bill
    assert isinstance(bill, GasBill)
    assert bill.amount_within_due_date.value == Decimal("4052.00")
    assert bill.energy_mmbtu.value == Decimal("2.5")
    assert bill.meter_rent.not_printed
    assert client.calls[0]["messages"][0]["content"][-1]["text"] == PROMPT


def test_gas_conversion_applies_the_evidence_rules():
    wire = gas_wire()
    wire["gas_charges"] = absent()  # required: the claim is refused
    wire["gst"].update(quote="GST 612.00 CR")
    bill = extract(wire)[0].bill
    assert bill.gas_charges.value is None and not bill.gas_charges.not_printed
    assert bill.gst.value is None


def test_wire_schema_has_no_unions():
    assert "anyOf" not in json.dumps(WireGasBill.model_json_schema())


def test_default_document_type_is_electricity(wire):
    result = extract_document(
        image_bytes("PNG"), "image/png", "ocr", client=FakeClient(reply(json.dumps(wire)))
    )
    assert type(result.bill).__name__ == "ElectricityBill"
    assert DocumentType.__args__ == ("electricity_bill", "gas_bill")


@pytest.mark.parametrize("document_type", ["electricity_bill", "gas_bill"])
def test_wrong_document_raises_a_fixed_message(document_type):
    names = GAS if document_type == "gas_bill" else PRINTED
    unread = {
        name: {"value": "", "page": 0, "quote": "", "missing_reason": "SECRET-TEXT-123",
               "not_printed": False}
        for name in names
    }
    with pytest.raises(NoFieldsRead) as caught:
        extract_document(
            image_bytes("PNG"), "image/png", "SECRET-TEXT-123",
            client=FakeClient(reply(json.dumps(unread))), document_type=document_type,
        )
    assert isinstance(caught.value, ValueError)  # the api's existing except still applies
    assert str(caught.value) == "no field of the selected document type could be read"
    assert caught.value.__cause__ is None and caught.value.__context__ is None


def test_unknown_document_type_makes_no_llm_call():
    client = FakeClient()
    with pytest.raises(ValueError, match="unsupported document type"):
        extract_document(b"x", "image/png", "", client=client, document_type="rent_agreement")
    assert client.calls == []


# --- checks ---


def test_a_consistent_gas_bill_is_ok():
    findings = by_code(gas_bill())
    assert set(findings) == {"components_sum", "late_surcharge"}
    assert {f.status for f in findings.values()} == {"ok"}


def test_components_mismatch_is_a_warning():
    f = by_code(gas_bill(amount_within_due_date="5052.00"))["components_sum"]
    assert (f.status, f.severity, f.confidence) == ("flagged", "warning", "medium")
    assert "1000.00 more" in f.evidence.arithmetic


def test_components_unreadable_line_is_unsure():
    f = by_code(gas_bill(meter_rent=None))["components_sum"]
    assert f.status == "unsure" and f.evidence.missing_fields == ["meter_rent"]


def test_components_not_printed_line_counts_as_zero():
    f = by_code(gas_bill(meter_rent=NOT_PRINTED, amount_within_due_date="4012.00"))[
        "components_sum"
    ]
    assert (f.status, f.confidence) == ("ok", "medium")
    assert f.evidence.not_printed_fields == ["meter_rent"]


def test_components_gap_with_an_absent_line_is_unsure():
    assert by_code(gas_bill(meter_rent=NOT_PRINTED))["components_sum"].status == "unsure"


def test_surcharge_not_matching_the_printed_line_is_flagged():
    f = by_code(gas_bill(amount_after_due_date="4600.00"))["late_surcharge"]
    assert (f.status, f.severity) == ("flagged", "warning")
    assert "405.20" in f.evidence.arithmetic


def test_a_lower_after_due_amount_is_flagged_even_if_the_line_agrees():
    bill = gas_bill(amount_after_due_date="4000.00", late_payment_surcharge="-52.00")
    assert by_code(bill)["late_surcharge"].status == "flagged"


def test_unreadable_surcharge_line_is_unsure():
    f = by_code(gas_bill(late_payment_surcharge=None))["late_surcharge"]
    assert f.status == "unsure" and f.evidence.missing_fields == ["late_payment_surcharge"]


@pytest.mark.parametrize(("after", "status"), [("4457.20", "ok"), ("6000.00", "flagged")])
def test_without_a_surcharge_line_the_broad_band_applies(after, status):
    bill = gas_bill(late_payment_surcharge=NOT_PRINTED, amount_after_due_date=after)
    assert by_code(bill)["late_surcharge"].status == status


@pytest.mark.parametrize("amount", ["0", "-50"])
def test_surcharge_with_nothing_payable_is_unsure(amount):
    bill = gas_bill(
        amount_within_due_date=amount, amount_after_due_date=amount, late_payment_surcharge="0"
    )
    assert by_code(bill)["late_surcharge"].status == "unsure"


def test_surcharge_rounding_below_zero_is_within_tolerance():
    bill = gas_bill(amount_after_due_date="4051.50", late_payment_surcharge="0")
    f = by_code(bill)["late_surcharge"]
    assert (f.status, f.confidence) == ("ok", "medium")


def test_gas_arrears_are_explained():
    f = by_code(gas_bill(arrears="100", amount_within_due_date="4152.00"))["arrears_present"]
    assert f.severity == "info"


def test_an_all_unreadable_gas_bill_is_only_unsure():
    bill = gas_bill(**{name: None for name in GAS})
    assert {f.status for f in run_checks(bill)} == {"unsure"}


def test_single_bill_findings_have_no_document_id_key():
    for bill in (gas_bill(), consistent_bill(arrears="5")):
        for finding in run_checks(bill):
            for item in finding.model_dump(mode="json")["evidence"]["items"]:
                assert set(item) == {"field", "value", "page", "quote"}


# --- previous month ---

LAST_MONTH = {"billing_month": "DEC 25"}


def compare(bill=None, **previous):
    return compare_with_previous(
        bill or gas_bill(), gas_bill(**{**LAST_MONTH, **previous}), previous_id=7
    )


def test_similar_month_is_ok_and_marks_the_other_bills_evidence():
    f = compare(energy_mmbtu="2.4")
    assert (f.code, f.status, f.severity) == ("previous_month", "ok", "info")
    items = f.model_dump(mode="json")["evidence"]["items"]
    assert [i.get("document_id") for i in items] == [None, None, 7, 7]
    assert "document_id" not in items[0]


@pytest.mark.parametrize(
    "previous", [{"energy_mmbtu": "1.0"}, {"amount_within_due_date": "1000.00"}]
)
def test_a_big_rise_is_shown_but_never_flagged(previous):
    f = compare(**previous)
    assert f.status == "unsure"
    assert "->" in f.evidence.arithmetic


@pytest.mark.parametrize(("before", "status"), [("2.5", "ok"), ("1.67", "ok"), ("1.66", "unsure")])
def test_rise_threshold(before, status):
    assert compare(energy_mmbtu=before).status == status  # 50% over 1.667 is 2.5


@pytest.mark.parametrize(
    "previous", [{"consumer_number": "TEST-0000002"}, {"company": "SSGC"}]
)
def test_another_account_is_unsure_and_copies_nothing(previous):
    f = compare(**previous)
    assert f.status == "unsure"
    assert f.evidence.items == [] and f.evidence.arithmetic == ""


def test_company_and_number_spelling_differences_are_the_same_account():
    f = compare(company="Sui Northern Gas Pipelines Ltd", consumer_number="test 0000001")
    assert f.status == "ok"


@pytest.mark.parametrize("month", ["NOV 25", "JAN 26", "FEB 26", "DEC 24"])
def test_only_the_month_just_before_is_compared(month):
    assert compare(billing_month=month).status == "unsure"


@pytest.mark.parametrize(
    "name",
    ["company", "consumer_number", "billing_month", "energy_mmbtu", "amount_within_due_date"],
)
def test_unreadable_on_either_side_is_unsure(name):
    earlier = compare(**{name: None})
    assert earlier.status == "unsure" and earlier.evidence.missing_fields == [f"previous.{name}"]
    current = compare(bill=gas_bill(**{name: None}))
    assert current.status == "unsure" and current.evidence.missing_fields == [name]


@pytest.mark.parametrize("before", ["0", "-10"])
def test_zero_or_credit_last_month_is_unsure(before):
    assert compare(amount_within_due_date=before).status == "unsure"


@pytest.mark.parametrize(
    ("field", "current", "earlier"),
    [
        ("consumer_number", "-", "- -"),
        ("consumer_number", "N/A", "n/a"),
        ("consumer_number", "XXXXXXX", "XXXXXXX"),
        ("consumer_number", "******123456", "******123456"),
        ("company", "\u0633\u0648\u0626\u06cc A", "\u0633\u0648\u0626\u06cc B"),
        ("company", "Gas Company", "Gas Company"),
    ],
)
def test_an_unidentifiable_account_is_never_matched(field, current, earlier):
    f = compare(bill=gas_bill(**{field: current}), **{field: earlier})
    assert f.status == "unsure"
    assert f.evidence.items == [] and f.evidence.arithmetic == ""


@pytest.mark.parametrize("name", ["energy_mmbtu", "amount_within_due_date"])
def test_zero_this_month_is_unsure(name):
    assert compare(bill=gas_bill(**{name: "0"})).status == "unsure"
