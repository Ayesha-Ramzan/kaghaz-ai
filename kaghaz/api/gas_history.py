"""The previous-month finding for a gas bill: pick the earlier bill, let checks compare.

Stored fields are bill values, so nothing here logs more than a document id.
"""

import logging

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from kaghaz.checks import Evidence, Finding, compare_with_previous

# The checks module's own normalisation: with a second copy here, the api could
# pick a bill that the comparison then calls a different account (or miss one).
from kaghaz.checks.gas import _account, _company
from kaghaz.db import Document, DocumentStatus
from kaghaz.schemas.gas import GasBill

log = logging.getLogger(__name__)


def _account_key(bill: GasBill) -> tuple[str, str] | None:
    if bill.company.value is None or bill.consumer_number.value is None:
        return None
    company, number = _company(bill.company.value), _account(bill.consumer_number.value)
    return (company, number) if company and number else None


def _unsure(title: str, missing: list[str] | None = None) -> Finding:
    return Finding(
        code="previous_month",
        severity="info",
        status="unsure",
        confidence="low",
        title=title,
        evidence=Evidence(missing_fields=missing or []),
    )


def previous_month_finding(
    sessions: sessionmaker[Session], document_id: int, bill: GasBill
) -> Finding:
    """Compare with the same account's latest earlier ready bill in our database."""
    missing = [
        name
        for name in ("company", "consumer_number", "billing_month")
        if getattr(bill, name).value is None
    ]
    if missing:
        return _unsure("This bill could not be compared with the previous month", missing)
    key = _account_key(bill)
    if key is None:
        return _unsure("The account on this bill could not be identified")

    with sessions() as session:
        rows = session.execute(
            select(Document.id, Document.fields).where(
                Document.status == DocumentStatus.READY,
                Document.type == "gas_bill",
                Document.id != document_id,
            )
        ).all()
    earlier: list[tuple] = []
    for other_id, fields in rows:
        try:
            other = GasBill.model_validate(fields)
        except ValidationError:
            log.warning("document %s: stored gas fields are unreadable", other_id)
            continue
        month = other.billing_month.value
        if month and month < bill.billing_month.value and _account_key(other) == key:
            earlier.append((month, other_id, other))
    if not earlier:
        return _unsure("No earlier bill for this account has been uploaded")
    # The latest month; of two uploads of that month, the newer one.
    _, previous_id, previous = max(earlier, key=lambda item: item[:2])
    return compare_with_previous(bill, previous, previous_id=previous_id)
