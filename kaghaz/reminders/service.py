"""Planning and sending reminders. Logs carry ids and codes, never values."""

import asyncio
import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select, update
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
    due_events,
    message_text,
    plan_send_dates,
    send_moment,
    today_in_karachi,
)

log = logging.getLogger(__name__)
# Reserve a send long enough for the webhook's normal timeout. On failure,
# release the reservation and start the configured retry delay.
SEND_TIMEOUT_SECONDS = 30
SEND_LEASE = timedelta(minutes=2)


def _utc(value: datetime) -> datetime:
    # SQLite returns naive datetimes; everything stored is UTC.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def plan_new_documents(sessions: sessionmaker[Session], settings: Settings, now: datetime) -> None:
    """Create reminders for ready documents not looked at yet.

    If the process dies half way (the savepoints may already be committed, on
    SQLite), the document is planned again next time, and the unique
    (document, day) key makes that safe.
    """
    with sessions() as session:
        ids = session.scalars(
            select(Document.id).where(
                Document.status == DocumentStatus.READY,
                Document.reminders_planned.is_(False),
            )
        ).all()
    for document_id in ids:
        with sessions.begin() as session:
            document = session.get_one(Document, document_id)
            for kind, due in due_events(document.type, document.fields, today_in_karachi(now)):
                for send_on in plan_send_dates(due, now, settings.reminder_days):
                    try:
                        with session.begin_nested():
                            session.add(Reminder(document_id=document_id, kind=kind, due_date=due, send_on=send_on))
                    except IntegrityError:
                        pass  # already planned
            document.reminders_planned = True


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
                attempt = reminder.attempts + 1
                claim = session.execute(
                    update(Reminder)
                    .where(
                        Reminder.id == reminder_id,
                        Reminder.attempts == attempt - 1,
                        Reminder.attempts < settings.reminder_max_attempts,
                        Reminder.sent_at.is_(None),
                        or_(Reminder.next_attempt_at.is_(None), Reminder.next_attempt_at <= now),
                    )
                    .values(attempts=attempt, next_attempt_at=now + SEND_LEASE)
                    .execution_options(synchronize_session=False)
                )
                if claim.rowcount == 1:
                    text = message_text(document.id, document.fields, reminder.due_date, today, reminder.kind)
        if text is None:
            continue

        retry_after = None
        try:
            async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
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

        with sessions.begin() as session:
            session.execute(
                update(Reminder)
                .where(
                    Reminder.id == reminder_id,
                    Reminder.attempts == attempt,
                    Reminder.sent_at.is_(None),
                )
                .values(next_attempt_at=now + max(gap, timedelta(seconds=retry_after or 0)))
            )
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
