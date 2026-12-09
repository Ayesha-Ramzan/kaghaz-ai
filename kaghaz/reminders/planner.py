"""Pure rules: which days to remind on, and what the message says.

Nothing here logs. Messages contain bill values, so callers must not either.
"""

from collections.abc import Sequence
from calendar import monthrange
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

# Fixed on purpose, not the TZ env var: a container with TZ=UTC must still send
# at 09:00 in Pakistan. (Slim images need the tzdata package for ZoneInfo.)
KARACHI = ZoneInfo("Asia/Karachi")
SEND_AT = time(9, 0)
COMPANY_MAX = 40


def send_moment(send_on: date) -> datetime:
    return datetime.combine(send_on, SEND_AT, tzinfo=KARACHI)


def today_in_karachi(now: datetime) -> date:
    # Around UTC midnight this is already (or still) a different calendar day.
    return now.astimezone(KARACHI).date()


def plan_send_dates(due: date, now: datetime, days: Sequence[int]) -> list[date]:
    """Dates to remind on: `days` before the due date, if 09:00 that day is not past."""
    dates = (due - timedelta(days=n) for n in days)
    return sorted(d for d in dates if send_moment(d) >= now)


def _entry(fields: object, name: str) -> object:
    """A field's value, only if it was read with evidence."""
    entry = fields.get(name) if isinstance(fields, dict) else None
    if not isinstance(entry, dict) or not entry.get("evidence"):
        return None
    return entry.get("value")


def due_date_from_fields(fields: object) -> date | None:
    return _field_date(fields, "due_date")


def _field_date(fields: object, name: str) -> date | None:
    value = _entry(fields, name)
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def due_events(document_type: str | None, fields: object, today: date) -> list[tuple[str, date]]:
    if document_type != "rent_agreement":
        due = due_date_from_fields(fields)
        return [("bill", due)] if due else []
    start, end = _field_date(fields, "start_date"), _field_date(fields, "end_date")
    if not end or end < today or (start and end < start):
        return []
    events = [("renewal", end)]
    value = _entry(fields, "rent_payment_day")
    if not start or not isinstance(value, str):
        return events
    try:
        day = Decimal(value)
    except InvalidOperation:
        return events
    if not day.is_finite() or not 1 <= day <= 31 or day != int(day):
        return events
    first = max(start, today)
    first_month, last_month = first.year * 12 + first.month - 1, end.year * 12 + end.month - 1
    for month_index in range(first_month, last_month + 1):
        year, zero_month = divmod(month_index, 12)
        month = zero_month + 1
        if day <= monthrange(year, month)[1]:
            due = date(year, month, int(day))
            if first <= due <= end:
                events.append(("rent", due))
    return events


def _clean(value: object, limit: int) -> str:
    """One short printable line: the text comes from OCR/LLM and is not trusted."""
    if not isinstance(value, str):
        return ""
    text = " ".join("".join(c for c in value if c.isprintable() or c.isspace()).split())
    return text[:limit]


def message_text(document_id: int, fields: object, due: date, today: date, kind: str = "bill") -> str:
    """`today`, not the planned day: a reminder delayed by an outage says how long is left."""
    company = _clean(_entry(fields, "company"), COMPANY_MAX) or "Your"
    title = f"{company} bill"
    month = _entry(fields, "billing_month")
    if isinstance(month, str):
        try:
            title += f" for {date.fromisoformat(month):%B %Y}"
        except ValueError:
            pass
    days = (due - today).days
    when = "is due today" if days <= 0 else f"is due in {days} day{'s' if days != 1 else ''}"
    if kind == "renewal":
        return f"Check your rent agreement renewal by {due:%d %B %Y}.\nDetails: /documents/{document_id}"
    if kind == "rent":
        title = "Your rent"
    lines = [f"{title} {when}.", f"Last date: {due.day} {due:%B %Y}"]
    amount = _entry(fields, "rent_amount" if kind == "rent" else "amount_within_due_date")
    if isinstance(amount, str):
        try:
            value = Decimal(amount)
        except InvalidOperation:
            value = None
        if value is not None and value.is_finite():
            lines.append(f"Amount: Rs {value:,.2f}")
    lines.append(f"Details: /documents/{document_id}")
    return "\n".join(lines)
