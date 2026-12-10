"""Planning and sending reminders. Logs carry ids and codes, never values."""

import asyncio
import logging
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from kaghaz.config import Settings
from kaghaz.db import Document, DocumentStatus, Reminder
from kaghaz.reminders.notifier import (
    Notifier,
    NotifierError,
    NotifierRateLimited,
    NotifierRejected,
)
from kaghaz.reminders.planner import (
    KARACHI,
    due_date_from_fields,
    lease_from_fields,
    message_text,
    plan_send_dates,
    rent_due_dates,
    send_moment,
    today_in_karachi,
)

log = logging.getLogger(__name__)

BILL_TYPES = ("electricity_bill", "gas_bill")


def _utc(value: datetime) -> datetime:
    # SQLite returns naive datetimes; everything stored is UTC.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _events(
    document: Document, settings: Settings, now: datetime
) -> tuple[list[tuple[str, date, list[int]]], bool]:
    """(kind, due date, days before) to remind about, and whether planning is complete."""
    if document.type in BILL_TYPES:
        due = due_date_from_fields(document.fields)
        if due is None:
            # Missing, unreadable or without evidence: plan nothing, say so by code.
            log.info("document %s: no usable due date, no reminders", document.id)
            return [], True
        return [("bill", due, settings.reminder_days)], True
    if document.type != "rent_agreement":
        return [], True
    lease = lease_from_fields(document.fields)
    if lease is None:
        log.info("document %s: no usable lease dates and payment day", document.id)
        return [], True
    today = today_in_karachi(now)
    if lease.end < today:
        return [], True
    events = [("rent", due, settings.reminder_days) for due in rent_due_dates(lease, today)]
    events.append(("renewal", lease.end, settings.renewal_reminder_days))
    return events, False


def _plan_document(session: Session, document: Document, settings: Settings, now: datetime) -> None:
    events, complete = _events(document, settings, now)
    planned = {
        tuple(row)
        for row in session.execute(
            select(Reminder.kind, Reminder.due_date, Reminder.send_on).where(
                Reminder.document_id == document.id
            )
        )
    }
    for kind, due, days in events:
        for send_on in plan_send_dates(due, now, days):
            if (kind, due, send_on) in planned:
                continue
            try:
                with session.begin_nested():
                    session.add(
                        Reminder(
                            document_id=document.id, kind=kind, due_date=due, send_on=send_on
                        )
                    )
            except IntegrityError:
                pass  # already planned
    document.reminders_planned = complete


def plan_new_documents(sessions: sessionmaker[Session], settings: Settings, now: datetime) -> None:
    """Create missing reminders for ready documents that are not finished with.

    Safe to repeat: after a crash half way, and every tick for a running lease,
    only rows that do not exist yet are added, and the unique key backs that up.
    """
    with sessions() as session:
        ids = session.scalars(
            select(Document.id).where(
                Document.status == DocumentStatus.READY,
                Document.reminders_planned.is_(False),
            )
        ).all()
    for document_id in ids:
        try:
            with sessions.begin() as session:
                _plan_document(session, session.get_one(Document, document_id), settings, now)
        except Exception as exc:  # noqa: BLE001 - one bad row must not stop planning or sending
            log.error("document %s: planning failed (%s)", document_id, type(exc).__name__)


async def send_due_reminders(
    sessions: sessionmaker[Session],
    settings: Settings,
    notifier: Notifier | None,
    now: datetime,
) -> None:
    if notifier is None:
        return  # not configured: reminders stay unsent, and visible in the table
    local = now.astimezone(KARACHI)
    today = today_in_karachi(now)
    gap = timedelta(seconds=settings.reminder_retry_seconds)
    with sessions() as session:
        # Only rows that can be sent now: otherwise every tick would load every
        # old or overdue reminder (and its document) for ever.
        ids = session.scalars(
            select(Reminder.id)
            .where(
                Reminder.sent_at.is_(None),
                Reminder.attempts < settings.reminder_max_attempts,
                Reminder.send_on <= today,
                Reminder.due_date >= today,
            )
            .order_by(Reminder.send_on, Reminder.id)
        ).all()
    for reminder_id in ids:
        text = None
        with sessions.begin() as session:
            reminder = session.get_one(Reminder, reminder_id)
            document = session.get(Document, reminder.document_id)
            due_now = (
                send_moment(reminder.send_on) <= local
                # A stale reminder ("due in 3 days") is not sent once the date has passed.
                and reminder.due_date >= today
                and (reminder.next_attempt_at is None or _utc(reminder.next_attempt_at) <= now)
            )
            if due_now and document is not None:
                text = message_text(
                    document.id, document.fields, reminder.due_date, today, reminder.kind
                )
                # Claimed before sending: a crash mid-send still counts as an attempt.
                reminder.attempts += 1
                reminder.next_attempt_at = now + gap
                attempt = reminder.attempts
        if text is None:
            continue

        retry_after = None
        try:
            await notifier.send(text)
        except NotifierRateLimited as exc:
            retry_after = exc.retry_after
            failure = "rate limited"
        except NotifierError as exc:
            failure = type(exc).__name__
            if isinstance(exc, NotifierRejected):
                failure += f" {exc.status_code}"
        except Exception as exc:  # noqa: BLE001 - one bad send must not stop the others
            failure = type(exc).__name__
        else:
            with sessions.begin() as session:
                session.get_one(Reminder, reminder_id).sent_at = now
            log.info("reminder %s sent", reminder_id)
            continue

        if retry_after:
            with sessions.begin() as session:
                reminder = session.get_one(Reminder, reminder_id)
                reminder.next_attempt_at = now + max(gap, timedelta(seconds=retry_after))
        if attempt >= settings.reminder_max_attempts:
            log.error("reminder %s gave up after %s attempts (%s)", reminder_id, attempt, failure)
        else:
            log.warning("reminder %s attempt %s failed (%s)", reminder_id, attempt, failure)


async def run_tick(
    sessions: sessionmaker[Session],
    settings: Settings,
    notifier: Notifier | None,
    now: datetime,
) -> None:
    # SQLite keeps no offset, so everything stored must already be UTC.
    now = now.astimezone(UTC)
    plan_new_documents(sessions, settings, now)
    await send_due_reminders(sessions, settings, notifier, now)


async def reminder_loop(
    sessions: sessionmaker[Session],
    settings: Settings,
    notifier: Notifier | None,
    clock: Callable[[], datetime],
) -> None:
    """Runs until cancelled at shutdown. A failing tick is logged and retried."""
    while True:
        try:
            await run_tick(sessions, settings, notifier, clock())
        except Exception as exc:  # noqa: BLE001 - the loop must survive a bad tick
            log.error("reminder tick crashed: %s", type(exc).__name__)
        await asyncio.sleep(settings.reminder_tick_seconds)
