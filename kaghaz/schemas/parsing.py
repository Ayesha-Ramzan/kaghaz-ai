"""Strict parsers for values as printed on Pakistani bills.

Each parser raises ValueError rather than guessing: a misread amount or date is
worse than a missing one. Error messages never contain the input, because it is
document content and exceptions end up in logs.
"""

import re
from datetime import date, datetime
from decimal import Decimal

# Western (12,345,678) and lakh (1,23,45,678) grouping both appear on bills.
_NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3}|\d+)"
# At most two decimals, so a European-style "12.345" is rejected, not read as 12.
_MONEY = re.compile(
    rf"(?P<sign1>-)?\s*(?:(?:rs|pkr)\.?\s*)?(?P<sign2>-)?\s*"
    rf"(?P<number>{_NUMBER}(?:\.\d{{1,2}})?)"
    rf"\s*(?:/-|/=)?\s*(?P<credit>cr\.?|-)?",
    re.IGNORECASE,
)
_QUANTITY = re.compile(rf"{_NUMBER}(?:\.\d+)?")

# Day comes first in Pakistan: 03/12/2026 is 3 December.
_DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y", "%d %b %Y", "%d %b %y", "%d %B %Y", "%d %B %y")
_MONTH_FORMATS = ("%b %Y", "%b %y", "%B %Y", "%B %y", "%m %Y", "%Y %m")


def parse_money(raw: object) -> Decimal:
    if isinstance(raw, Decimal):
        if not raw.is_finite():
            raise ValueError("amount is not finite")
        return raw
    if isinstance(raw, int) and not isinstance(raw, bool):
        return Decimal(raw)
    if not isinstance(raw, str):
        raise ValueError("amount must be a string, int or Decimal, never a float")
    text = raw.strip()
    # Accounting style: (1,234) is a credit.
    bracketed = text.startswith("(") and text.endswith(")")
    if bracketed:
        text = text[1:-1].strip()
    match = _MONEY.fullmatch(text)
    if match is None:
        raise ValueError("unrecognised amount format")
    signs = sum(bool(match[g]) for g in ("sign1", "sign2", "credit")) + bracketed
    if signs > 1:
        raise ValueError("conflicting sign markers")
    value = Decimal(match["number"].replace(",", ""))
    return -value if signs else value


def parse_quantity(raw: object) -> Decimal:
    """Units and meter readings: never negative, never a float."""
    if isinstance(raw, (Decimal, int)) and not isinstance(raw, bool):
        value = Decimal(raw)
        if not value.is_finite() or value < 0:
            raise ValueError("quantity must be a non-negative number")
        return value
    if not isinstance(raw, str) or _QUANTITY.fullmatch(raw.strip()) is None:
        raise ValueError("unrecognised quantity format")
    return Decimal(raw.strip().replace(",", ""))


def _plausible(value: date) -> date:
    # "0026" parses as a year and would break reminders.
    if not 2000 <= value.year <= 2100:
        raise ValueError("implausible year")
    return value


def _parse_with(text: str, formats: tuple[str, ...]) -> date:
    for fmt in formats:
        try:
            parsed = datetime.strptime(text, fmt).date()
        except ValueError:
            continue
        return _plausible(parsed)
    raise ValueError("unrecognised date format")


def parse_date(raw: object) -> date:
    if isinstance(raw, date):
        return _plausible(raw)
    if not isinstance(raw, str):
        raise ValueError("date must be a string or date")
    text = " ".join(raw.split())
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        # Treat "09-DEC-26", "09.12.2026" and "9 Dec, 2026" alike.
        if re.fullmatch(r"\d{1,2}([-./])\d{1,2}\1\d{2,4}", text):
            text = re.sub(r"[-.]", "/", text)
        else:
            text = " ".join(re.sub(r"[-.,]", " ", text).split())
    return _parse_with(text, _DATE_FORMATS)


def parse_month(raw: object) -> date:
    """A billing month, returned as the first day of that month."""
    if isinstance(raw, date):
        return _plausible(raw.replace(day=1))
    if not isinstance(raw, str):
        raise ValueError("month must be a string or date")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw.strip()):
        # What model_dump writes: a stored bill must load back.
        return _plausible(parse_date(raw).replace(day=1))
    text = " ".join(re.sub(r"[-./,']", " ", raw).split())
    return _parse_with(text, _MONTH_FORMATS)
