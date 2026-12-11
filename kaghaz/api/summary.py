"""The short line per document in the history list.

Only the few fields named here ever reach the list, so names, account, consumer
and reference numbers stay on the document page.
"""

import re
from datetime import date

from pydantic import BaseModel

from kaghaz.db import Document, DocumentStatus

# Titles are document text. Use known provider labels rather than echoing text
# that an extractor may have mistaken for a provider (such as the account holder).
_PROVIDERS = {
    "electricity_bill": {
        "FESCO": ("Faisalabad Electric Supply Company",),
        "GEPCO": ("Gujranwala Electric Power Company",),
        "HAZECO": ("Hazara Electric Supply Company",),
        "HESCO": ("Hyderabad Electric Supply Company",),
        "IESCO": ("Islamabad Electric Supply Company",),
        "K-Electric": ("KE", "Karachi Electric"),
        "LESCO": ("Lahore Electric Supply Company",),
        "MEPCO": ("Multan Electric Power Company",),
        "PESCO": ("Peshawar Electric Supply Company",),
        "QESCO": ("Quetta Electric Supply Company",),
        "SEPCO": ("Sukkur Electric Power Company",),
        "TESCO": ("Tribal Electric Supply Company",),
    },
    "gas_bill": {
        "SNGPL": ("Sui Northern Gas Pipelines", "Sui Northern Gas Pipelines Limited"),
        "SSGC": ("Sui Southern Gas Company", "Sui Southern Gas Company Limited"),
    },
    "bank_statement": {
        "ABL": ("Allied Bank", "Allied Bank Limited"),
        "Askari Bank": ("Askari Bank Limited",),
        "Bank Alfalah": ("Bank Alfalah Limited",),
        "Bank AL Habib": ("Bank AL Habib Limited",),
        "BankIslami": ("BankIslami Pakistan Limited",),
        "Bank of Punjab": ("BOP", "The Bank of Punjab"),
        "Faysal Bank": ("Faysal Bank Limited",),
        "HBL": ("Habib Bank", "Habib Bank Limited"),
        "Habib Metropolitan Bank": ("HabibMetro", "Habib Metropolitan Bank Limited"),
        "JS Bank": ("JS Bank Limited",),
        "MCB Bank": ("MCB", "MCB Bank Limited"),
        "Meezan Bank": ("Meezan Bank Limited",),
        "National Bank of Pakistan": ("NBP",),
        "Standard Chartered": ("Standard Chartered Bank", "Standard Chartered Bank Pakistan Limited"),
        "UBL": ("United Bank", "United Bank Limited"),
    },
}
_AMOUNT = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")


class Summary(BaseModel):
    title: str | None = None
    billing_month: str | None = None
    due_date: str | None = None
    # Decimal text, never a float.
    amount: str | None = None
    flagged: int = 0


def _read(fields: dict | None, name: str) -> str | None:
    """A field's value, only if it was read with evidence."""
    entry = (fields or {}).get(name)
    if not isinstance(entry, dict) or not entry.get("evidence"):
        return None
    value = entry.get("value")
    return value if isinstance(value, str) else None


def _provider_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.casefold())


_TITLES = {
    kind: {_provider_key(alias): title for title, aliases in providers.items() for alias in (title, *aliases)}
    for kind, providers in _PROVIDERS.items()
}


def _title(kind: str, text: str | None) -> str | None:
    return _TITLES.get(kind, {}).get(_provider_key(text)) if text else None


def _date(fields: dict | None, name: str) -> str | None:
    value = _read(fields, name)
    if not value:
        return None
    try:
        return value if date.fromisoformat(value).isoformat() == value else None
    except ValueError:
        return None


def _amount(fields: dict | None, name: str) -> str | None:
    value = _read(fields, name)
    return value if value and _AMOUNT.fullmatch(value) else None


def summarize(document: Document) -> Summary | None:
    if document.status != DocumentStatus.READY:
        return None
    fields = document.fields
    flagged = sum(f.get("status") == "flagged" for f in document.findings or [])
    if document.type == "rent_agreement":
        return Summary(
            title="Rent agreement",
            due_date=_date(fields, "end_date"),
            amount=_amount(fields, "rent_amount"),
            flagged=flagged,
        )
    if document.type == "bank_statement":
        return Summary(
            title=_title(document.type, _read(fields, "bank_name")),
            billing_month=_date(fields, "start_date"),
            amount=_amount(fields, "closing_balance"),
            flagged=flagged,
        )
    return Summary(
        title=_title(document.type, _read(fields, "company")),
        billing_month=_date(fields, "billing_month"),
        due_date=_date(fields, "due_date"),
        amount=_amount(fields, "amount_within_due_date"),
        flagged=flagged,
    )
