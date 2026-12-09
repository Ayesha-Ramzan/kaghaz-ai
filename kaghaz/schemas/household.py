"""Read-only summaries of rent agreements and PKR bank statements."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict

from kaghaz.schemas.electricity import BillDate, Money, Quantity
from kaghaz.schemas.fields import Field


def _valid_payment_day(value: Field[Quantity]) -> Field[Quantity]:
    day = value.value
    if day is not None and (not 1 <= day <= 31 or day != int(day)):
        raise ValueError("monthly payment day must be a whole number from 1 to 31")
    return value


class RentAgreement(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    landlord: Field[str]
    tenant: Field[str]
    rent_amount: Field[Money]
    rent_payment_day: Annotated[Field[Quantity], AfterValidator(_valid_payment_day)]
    start_date: Field[BillDate]
    end_date: Field[BillDate]
    deposit: Field[Money]
    increase_clause: Field[str]
    notice_clause: Field[str]
    renewal_clause: Field[str]


class BankStatement(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    bank_name: Field[str]
    start_date: Field[BillDate]
    end_date: Field[BillDate]
    opening_balance: Field[Money]
    closing_balance: Field[Money]
    total_debits: Field[Money]
    total_credits: Field[Money]
    total_fees: Field[Money]
