"""Electricity bill (LESCO, K-Electric and other DISCOs)."""

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict

from kaghaz.schemas.fields import Field
from kaghaz.schemas.parsing import parse_date, parse_money, parse_month, parse_quantity

Money = Annotated[Decimal, BeforeValidator(parse_money)]
Quantity = Annotated[Decimal, BeforeValidator(parse_quantity)]
BillDate = Annotated[date, BeforeValidator(parse_date)]
# First day of the billed month.
BillMonth = Annotated[date, BeforeValidator(parse_month)]


# Charge lines a bill may simply not have. Everything else, including the energy
# charges and both amounts, must be on the bill, so it can only be read or
# unreadable, never "not printed" (a check must not treat it as zero).
NOT_PRINTABLE_OK = frozenset({"fpa", "gst", "electricity_duty", "tv_fee", "meter_rent", "arrears"})


def _must_be_on_the_bill(field: Field) -> Field:
    if field.not_printed:
        raise ValueError("this field cannot be marked not printed")
    return field


_REQUIRED = AfterValidator(_must_be_on_the_bill)


class ElectricityBill(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    company: Annotated[Field[str], _REQUIRED]
    # DISCOs print a reference number, a consumer number/ID, or both.
    reference_number: Annotated[Field[str], _REQUIRED]
    consumer_number: Annotated[Field[str], _REQUIRED]
    billing_month: Annotated[Field[BillMonth], _REQUIRED]
    issue_date: Annotated[Field[BillDate], _REQUIRED]
    due_date: Annotated[Field[BillDate], _REQUIRED]
    units: Annotated[Field[Quantity], _REQUIRED]
    previous_reading: Annotated[Field[Quantity], _REQUIRED]
    present_reading: Annotated[Field[Quantity], _REQUIRED]
    energy_charges: Annotated[Field[Money], _REQUIRED]
    fpa: Field[Money]  # fuel price/charge adjustment (FPA/FCA); can be negative
    gst: Field[Money]
    electricity_duty: Field[Money]
    tv_fee: Field[Money]
    meter_rent: Field[Money]
    arrears: Field[Money]
    amount_within_due_date: Annotated[Field[Money], _REQUIRED]
    amount_after_due_date: Annotated[Field[Money], _REQUIRED]
