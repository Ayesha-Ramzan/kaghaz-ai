"""Electricity bill (LESCO, K-Electric and other DISCOs)."""

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict

from kaghaz.schemas.fields import REQUIRED, Field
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


class ElectricityBill(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    company: Annotated[Field[str], REQUIRED]
    # DISCOs print a reference number, a consumer number/ID, or both.
    reference_number: Annotated[Field[str], REQUIRED]
    consumer_number: Annotated[Field[str], REQUIRED]
    billing_month: Annotated[Field[BillMonth], REQUIRED]
    issue_date: Annotated[Field[BillDate], REQUIRED]
    due_date: Annotated[Field[BillDate], REQUIRED]
    units: Annotated[Field[Quantity], REQUIRED]
    previous_reading: Annotated[Field[Quantity], REQUIRED]
    present_reading: Annotated[Field[Quantity], REQUIRED]
    energy_charges: Annotated[Field[Money], REQUIRED]
    fpa: Field[Money]  # fuel price/charge adjustment (FPA/FCA); can be negative
    gst: Field[Money]
    electricity_duty: Field[Money]
    tv_fee: Field[Money]
    meter_rent: Field[Money]
    arrears: Field[Money]
    amount_within_due_date: Annotated[Field[Money], REQUIRED]
    amount_after_due_date: Annotated[Field[Money], REQUIRED]
