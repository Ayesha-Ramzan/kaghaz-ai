"""Printed fields on domestic SNGPL and SSGC gas bills."""

from pydantic import BaseModel, ConfigDict

from kaghaz.schemas.electricity import BillDate, BillMonth, Money, Quantity
from kaghaz.schemas.fields import Field


class GasBill(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    company: Field[str]
    consumer_number: Field[str]
    billing_month: Field[BillMonth]
    issue_date: Field[BillDate]
    due_date: Field[BillDate]
    previous_reading: Field[Quantity]
    present_reading: Field[Quantity]
    energy_mmbtu: Field[Quantity]
    gross_calorific_value: Field[Quantity]
    gas_charges: Field[Money]
    fixed_charges: Field[Money]
    gst: Field[Money]
    meter_rent: Field[Money]
    arrears: Field[Money]
    late_payment_surcharge: Field[Money]
    amount_within_due_date: Field[Money]
    amount_after_due_date: Field[Money]
