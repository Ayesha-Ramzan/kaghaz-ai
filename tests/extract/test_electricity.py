import json
from datetime import date
from decimal import Decimal

import anthropic
import pytest
from conftest import PNG, FakeClient, reply

from kaghaz.extract import extract_electricity
from kaghaz.extract.electricity import PROMPT, WireElectricityBill, money_fields
from kaghaz.schemas.electricity import NOT_PRINTABLE_OK, ElectricityBill


def run(wire, pages=1):
    client = FakeClient(reply(json.dumps(wire)))
    return extract_electricity([PNG] * pages, "ocr", client=client)


def test_happy_path(wire):
    bill = run(wire)
    assert bill.amount_within_due_date.value == Decimal("12345.00")
    assert bill.amount_after_due_date.value == Decimal("13579")
    assert bill.fpa.value == Decimal("-120.50")
    assert bill.due_date.value == date(2026, 12, 15)
    assert bill.billing_month.value == date(2026, 11, 1)
    assert bill.units.value == Decimal("250")
    assert bill.company.value == "LESCO"
    assert bill.due_date.evidence.page == 1
    assert bill.due_date.evidence.quote == "due_date: 15 DEC 26"


def test_missing_field_keeps_the_reason(wire):
    wire["tv_fee"] = {
        "value": "", "page": 0, "quote": "", "missing_reason": "not printed", "not_printed": False
    }
    bill = run(wire)
    assert bill.tv_fee.value is None
    assert bill.tv_fee.missing_reason == "not printed"
    assert bill.gst.value == Decimal("1800")


@pytest.mark.parametrize(
    "change",
    [
        {"quote": ""},
        {"page": 0},
        {"page": 2},
        {"quote": "GST 9,999"},
        {"quote": "GST 11,800"},  # value is only part of a longer number
        {"quote": "GST 1,800.75"},
        {"quote": "GST 1,800 CR"},  # sign dropped
        {"quote": "GST -1,800"},
        {"quote": "GST - 1,800"},
        {"quote": "GST -Rs.1,800"},
        {"quote": "GST (1,800)"},
        {"quote": "GST CR 1,800"},
        {"quote": "GST 1,800/- CR"},
        {"quote": "GST 1,800 (CR)"},
        {"quote": "GST \u22121,800"},
    ],
)
def test_unsupported_value_is_not_trusted(wire, change):
    wire["gst"].update(change)
    bill = run(wire)
    assert bill.gst.value is None
    assert bill.gst.missing_reason


@pytest.mark.parametrize(("value", "quote"), [("1", "Units 1 234"), ("12", "on 12/12/2026")])
def test_partial_number_is_not_supported(wire, value, quote):
    wire["units"].update(value=value, quote=quote)
    assert run(wire).units.value is None


def test_adjacent_columns_still_support_a_value(wire):
    wire["present_reading"].update(quote="readings 1,000 1,250")
    assert run(wire).present_reading.value == Decimal("1250")


def test_unparseable_value_costs_only_that_field(wire):
    wire["due_date"].update(value="soon", quote="Due: soon")
    wire["arrears"].update(value="12.345", quote="Arrears 12.345")
    bill = run(wire)
    assert bill.due_date.value is None
    assert bill.due_date.evidence.quote == "Due: soon"
    assert bill.arrears.value is None
    assert bill.amount_within_due_date.value == Decimal("12345.00")


def not_printed(wire, name, **overrides):
    wire[name] = {
        "value": "", "page": 0, "quote": "", "missing_reason": "", "not_printed": True,
        **overrides,
    }


@pytest.mark.parametrize("name", sorted(NOT_PRINTABLE_OK))
def test_a_charge_line_can_be_not_printed(wire, name):
    not_printed(wire, name)
    field = getattr(run(wire), name)
    assert field.not_printed is True
    assert field.value is None and field.evidence is None


@pytest.mark.parametrize(
    "name", ["energy_charges", "amount_within_due_date", "amount_after_due_date", "units", "due_date", "company"]
)
def test_a_required_field_cannot_be_not_printed(wire, name):
    not_printed(wire, name)
    field = getattr(run(wire), name)
    assert field.not_printed is False
    assert field.value is None and field.missing_reason


@pytest.mark.parametrize("extra", [{"value": "35"}, {"quote": "TV fee 35"}])
def test_not_printed_beside_a_value_is_unreadable_not_absent(wire, extra):
    not_printed(wire, "tv_fee", **extra)
    field = run(wire).tv_fee
    assert field.not_printed is False
    assert field.value is None and field.missing_reason


def test_money_fields_are_the_decimal_amounts():
    assert money_fields(ElectricityBill) == {
        "energy_charges", "fpa", "gst", "electricity_duty", "tv_fee", "meter_rent",
        "arrears", "amount_within_due_date", "amount_after_due_date",
    }


def test_prompt_limits_not_printed_to_the_charge_lines():
    assert "not_printed" in PROMPT
    for name in NOT_PRINTABLE_OK:
        assert name in PROMPT


def test_requires_an_image():
    with pytest.raises(ValueError):
        extract_electricity([], "ocr", client=FakeClient())


def test_wire_schema_fits_structured_output_limits():
    schema = anthropic.transform_schema(WireElectricityBill)
    text = json.dumps(schema)
    assert "anyOf" not in text
    for obj in [schema, *schema["$defs"].values()]:
        assert obj["additionalProperties"] is False
        assert set(obj["required"]) == set(obj["properties"])
