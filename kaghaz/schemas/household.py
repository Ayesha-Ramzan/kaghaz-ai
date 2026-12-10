"""Rent agreements and PKR bank statements."""

import re
from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict

from kaghaz.schemas.electricity import BillDate, Money, Quantity
from kaghaz.schemas.fields import REQUIRED, Evidence, Field
from kaghaz.schemas.parsing import parse_money

_MARK = r"\(?\s*(cr|dr)\b\.?\s*\)?"
_SIDE = re.compile(rf"^(?:{_MARK}\s*)?(.*?)(?:\s*{_MARK})?$", re.IGNORECASE | re.DOTALL)


def _split_side(raw: str) -> tuple[str, str | None]:
    """"5,000 DR" -> ("5,000", "dr")."""
    # "5,000CR" has no word boundary before CR, so open one up.
    text = re.sub(r"(?<=\d)(?=(?:cr|dr)\b)", " ", raw.strip(), flags=re.IGNORECASE)
    before, body, after = _SIDE.match(text).groups()
    if before and after:
        raise ValueError("conflicting debit/credit markers")
    side = before or after
    return body, side.casefold() if side else None


def parse_balance(raw: object) -> Decimal:
    """A statement balance. Unlike on a bill, CR is money held and DR overdrawn."""
    if not isinstance(raw, str):
        return parse_money(raw)
    body, side = _split_side(raw)
    value = parse_money(body)
    if side is None:
        return value
    if value < 0:
        raise ValueError("conflicting sign markers")
    return -value if side == "dr" else value


def parse_magnitude(raw: object) -> Decimal:
    """A total or a transaction amount: the column gives the direction, not a sign."""
    if isinstance(raw, str):
        raw = _split_side(raw)[0]
    return abs(parse_money(raw))


Balance = Annotated[Decimal, BeforeValidator(parse_balance)]
Magnitude = Annotated[Decimal, BeforeValidator(parse_magnitude)]


def _payment_day(field: Field) -> Field:
    day = field.value
    if day is not None and not (1 <= day <= 31 and day == day.to_integral_value()):
        raise ValueError("the monthly payment day is a whole number from 1 to 31")
    return field


class RentAgreement(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    landlord: Annotated[Field[str], REQUIRED]
    tenant: Annotated[Field[str], REQUIRED]
    rent_amount: Annotated[Field[Money], REQUIRED]
    rent_payment_day: Annotated[Field[Quantity], REQUIRED, AfterValidator(_payment_day)]
    start_date: Annotated[Field[BillDate], REQUIRED]
    end_date: Annotated[Field[BillDate], REQUIRED]
    deposit: Annotated[Field[Money], REQUIRED]
    increase_clause: Annotated[Field[str], REQUIRED]
    notice_clause: Annotated[Field[str], REQUIRED]
    renewal_clause: Annotated[Field[str], REQUIRED]


class BankStatement(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    bank_name: Annotated[Field[str], REQUIRED]
    start_date: Annotated[Field[BillDate], REQUIRED]
    end_date: Annotated[Field[BillDate], REQUIRED]
    opening_balance: Annotated[Field[Balance], REQUIRED]
    closing_balance: Annotated[Field[Balance], REQUIRED]
    total_debits: Annotated[Field[Magnitude], REQUIRED]
    total_credits: Annotated[Field[Magnitude], REQUIRED]
    total_fees: Annotated[Field[Magnitude], REQUIRED]


class Debit(BaseModel):
    """One money-out row. `description` is untrusted text from the document."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    date: date
    description: str
    amount: Decimal
    evidence: Evidence
