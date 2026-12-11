"""The short line per document in the history list.

Only the few fields named here ever reach the list, so names, account, consumer
and reference numbers stay on the document page.
"""

import re

from pydantic import BaseModel

from kaghaz.db import Document, DocumentStatus

TITLE_MAX = 40
# Five or more digits, allowing separators: an account number or CNIC.
_LONG_NUMBER = re.compile(r"\d(?:[\s./-]*\d){4,}")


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


def _title(text: str | None) -> str | None:
    """Free text from the document: one short line, without long numbers."""
    if text is None:
        return None
    return " ".join(_LONG_NUMBER.sub(" ", text).split())[:TITLE_MAX] or None


def summarize(document: Document) -> Summary | None:
    if document.status != DocumentStatus.READY:
        return None
    fields = document.fields
    flagged = sum(f.get("status") == "flagged" for f in document.findings or [])
    if document.type == "rent_agreement":
        return Summary(
            title="Rent agreement",
            due_date=_read(fields, "end_date"),
            amount=_read(fields, "rent_amount"),
            flagged=flagged,
        )
    if document.type == "bank_statement":
        return Summary(
            title=_title(_read(fields, "bank_name")),
            billing_month=_read(fields, "start_date"),
            amount=_read(fields, "closing_balance"),
            flagged=flagged,
        )
    return Summary(
        title=_title(_read(fields, "company")),
        billing_month=_read(fields, "billing_month"),
        due_date=_read(fields, "due_date"),
        amount=_read(fields, "amount_within_due_date"),
        flagged=flagged,
    )
