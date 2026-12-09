"""Electricity bill (LESCO, K-Electric and other DISCOs)."""

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict

from kaghaz.schemas.fields import Field
from kaghaz.schemas.parsing import parse_date, parse_money, parse_month, parse_quantity

Money = Annotated[Decimal, BeforeValidator(parse_money)]
Quantity = Annotated[Decimal, BeforeValidator(parse_quantity)]
BillDate = Annotated[date, BeforeValidator(parse_date)]
# First day of the billed month.
BillMonth = Annotated[date, BeforeValidator(parse_month)]


class ElectricityBill(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    company: Field[str]
    # DISCOs print a reference number, a consumer number/ID, or both.
    reference_number: Field[str]
    consumer_number: Field[str]
    billing_month: Field[BillMonth]
    issue_date: Field[BillDate]
    due_date: Field[BillDate]
    units: Field[Quantity]
    previous_reading: Field[Quantity]
    present_reading: Field[Quantity]
    energy_charges: Field[Money]
    fpa: Field[Money]  # fuel price/charge adjustment (FPA/FCA); can be negative
    gst: Field[Money]
    electricity_duty: Field[Money]
    tv_fee: Field[Money]
    meter_rent: Field[Money]
    arrears: Field[Money]
    amount_within_due_date: Field[Money]
    amount_after_due_date: Field[Money]
