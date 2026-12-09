from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from kaghaz.schemas import Evidence, Field
from kaghaz.schemas.parsing import parse_date, parse_money, parse_month, parse_quantity


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Rs. 12,345.00", "12345.00"),
        ("12345/-", "12345"),
        ("PKR 1,23,456", "123456"),
        ("Rs12,345/=", "12345"),
        ("-1,234.50", "-1234.50"),
        ("Rs. -50", "-50"),
        ("1,234 CR", "-1234"),
        ("(250.75)", "-250.75"),
        ("250-", "-250"),
        ("0", "0"),
    ],
)
def test_parse_money(raw, expected):
    assert parse_money(raw) == Decimal(expected)


@pytest.mark.parametrize(
    "raw",
    ["", "-", "NIL", "12.345", "12.345,00", "1,2", "12 345", "-50 CR", "Rs. 100 + 20", 12.5],
)
def test_parse_money_rejects_ambiguous(raw):
    with pytest.raises(ValueError):
        parse_money(raw)


@pytest.mark.parametrize(
    "raw",
    ["2026-12-03", "03/12/2026", "03-12-26", "03.12.2026", "3 DEC 2026", "03-Dec-26", "3 December, 2026"],
)
def test_parse_date_is_day_first(raw):
    assert parse_date(raw) == date(2026, 12, 3)


@pytest.mark.parametrize("raw", ["12/25/2026", "31/02/2026", "soon", "DEC 2026", "03/12-2026", "03/12/0026"])
def test_parse_date_rejects(raw):
    with pytest.raises(ValueError):
        parse_date(raw)


@pytest.mark.parametrize("raw", ["NOV 26", "Nov-2026", "November 2026", "11/2026", "NOV'26", "2026-11", "2026-11-01", "2026-11-30"])
def test_parse_month(raw):
    assert parse_month(raw) == date(2026, 11, 1)


def test_parse_quantity():
    assert parse_quantity("12,345") == Decimal("12345")
    for bad in ("-5", "abc", 1.5):
        with pytest.raises(ValueError):
            parse_quantity(bad)


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"missing_reason": "  "},
        {"value": "x"},
        {"value": "x", "evidence": Evidence(page=1, quote="x"), "missing_reason": "why"},
    ],
)
def test_field_requires_value_with_evidence_or_reason(kwargs):
    with pytest.raises(ValidationError):
        Field[str](**kwargs)


def test_not_printed_field_has_no_value_or_evidence():
    field = Field[str](not_printed=True)
    assert field.value is None and field.evidence is None
    with pytest.raises(ValidationError):
        Field[str](not_printed=True, value="x", evidence=Evidence(page=1, quote="x"))
    with pytest.raises(ValidationError):
        Field[str](not_printed=True, evidence=Evidence(page=1, quote="x"))


def test_stored_fields_without_the_new_key_still_load():
    old = {"value": None, "evidence": None, "missing_reason": "not read"}
    assert Field[str].model_validate(old).not_printed is False
    # The JSON of an ordinary field is unchanged; the key appears only when true.
    assert "not_printed" not in Field[str](missing_reason="x").model_dump(mode="json")
    assert "not_printed" not in Field[str](missing_reason="x").model_dump()
    new = Field[str](not_printed=True).model_dump(mode="json")
    assert new["not_printed"] is True
    assert Field[str].model_validate(new) == Field[str](not_printed=True)
