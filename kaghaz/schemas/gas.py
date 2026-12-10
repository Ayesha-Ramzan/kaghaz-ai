"""Domestic gas bill (SNGPL and SSGC)."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict

from kaghaz.schemas.electricity import BillDate, BillMonth, Money, Quantity
from kaghaz.schemas.fields import REQUIRED, Field

# Lines a gas bill may simply not have; everything else must be on it.
GAS_NOT_PRINTABLE_OK = frozenset(
    {"fixed_charges", "gst", "meter_rent", "arrears", "late_payment_surcharge"}
)


class GasBill(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    company: Annotated[Field[str], REQUIRED]
    consumer_number: Annotated[Field[str], REQUIRED]
    billing_month: Annotated[Field[BillMonth], REQUIRED]
    issue_date: Annotated[Field[BillDate], REQUIRED]
    due_date: Annotated[Field[BillDate], REQUIRED]
    previous_reading: Annotated[Field[Quantity], REQUIRED]
    present_reading: Annotated[Field[Quantity], REQUIRED]
    energy_mmbtu: Annotated[Field[Quantity], REQUIRED]
    gross_calorific_value: Annotated[Field[Quantity], REQUIRED]
    gas_charges: Annotated[Field[Money], REQUIRED]
    fixed_charges: Field[Money]
    gst: Field[Money]
    meter_rent: Field[Money]
    arrears: Field[Money]
    # The extra amount for paying this bill late, when printed as its own line.
    late_payment_surcharge: Field[Money]
    amount_within_due_date: Annotated[Field[Money], REQUIRED]
    amount_after_due_date: Annotated[Field[Money], REQUIRED]
