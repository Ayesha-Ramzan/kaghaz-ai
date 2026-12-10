"""Pure rules: which days to remind on, and what the message says.

Nothing here logs. Messages contain bill values, so callers must not either.
"""

from calendar import monthrange
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

# Fixed on purpose, not the TZ env var: a container with TZ=UTC must still send
# at 09:00 in Pakistan. (Slim images need the tzdata package for ZoneInfo.)
KARACHI = ZoneInfo("Asia/Karachi")
SEND_AT = time(9, 0)
COMPANY_MAX = 40
# Rent is planned for the current month and this many after it.
RENT_MONTHS_AHEAD = 2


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
    return _date(fields, "due_date")


def _date(fields: object, name: str) -> date | None:
    value = _entry(fields, name)
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


@dataclass(frozen=True)
class Lease:
    start: date
    end: date
    payment_day: int


def lease_from_fields(fields: object) -> Lease | None:
    """Only when all three were read with evidence and agree with each other."""
    start, end = _date(fields, "start_date"), _date(fields, "end_date")
    raw = _entry(fields, "rent_payment_day")
    try:
        day = Decimal(raw) if isinstance(raw, str) else None
    except InvalidOperation:
        return None
    if start is None or end is None or end < start:
        return None
    if day is None or not day.is_finite() or not 1 <= day <= 31 or day != int(day):
        return None
    return Lease(start, end, int(day))


def rent_due_dates(lease: Lease, today: date) -> list[date]:
    """Payment dates from today, inside the lease and the planning window."""
    first = max(lease.start, today)
    month = today.year * 12 + today.month - 1
    dates = []
    for index in range(month, month + RENT_MONTHS_AHEAD + 1):
        year, zero_month = divmod(index, 12)
        # "The 31st" in a shorter month means its last day, not a skipped month.
        day = min(lease.payment_day, monthrange(year, zero_month + 1)[1])
        due = date(year, zero_month + 1, day)
        if first <= due <= lease.end:
            dates.append(due)
    return dates


def _clean(value: object, limit: int) -> str:
    """One short printable line: the text comes from OCR/LLM and is not trusted."""
    if not isinstance(value, str):
        return ""
    text = " ".join("".join(c for c in value if c.isprintable() or c.isspace()).split())
    return text[:limit]


def message_text(
    document_id: int, fields: object, due: date, today: date, kind: str = "bill"
) -> str:
    """`today`, not the planned day: a reminder delayed by an outage says how long is left.

    Rent messages take nothing from the agreement but the date and the amount:
    no names and no free text.
    """
    days = (due - today).days
    in_days = "today" if days <= 0 else f"in {days} day{'s' if days != 1 else ''}"
    if kind == "renewal":
        return "\n".join(
            [
                f"Your rent agreement ends {in_days}. Check whether to renew it.",
                f"End date: {due.day} {due:%B %Y}",
                f"Details: /documents/{document_id}",
            ]
        )
    if kind == "rent":
        title, amount_field = "Your rent", "rent_amount"
    else:
        company = _clean(_entry(fields, "company"), COMPANY_MAX) or "Your"
        title, amount_field = f"{company} bill", "amount_within_due_date"
        month = _entry(fields, "billing_month")
        if isinstance(month, str):
            try:
                title += f" for {date.fromisoformat(month):%B %Y}"
            except ValueError:
                pass
    lines = [f"{title} is due {in_days}.", f"Last date: {due.day} {due:%B %Y}"]
    amount = _entry(fields, amount_field)
    if isinstance(amount, str):
        try:
            value = Decimal(amount)
        except InvalidOperation:
            value = None
        if value is not None and value.is_finite():
            lines.append(f"Amount: Rs {value:,.2f}")
    lines.append(f"Details: /documents/{document_id}")
    return "\n".join(lines)
