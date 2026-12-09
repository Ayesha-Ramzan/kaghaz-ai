"""Reminders: planning rules, idempotent delivery, retries. Fake Discord via respx."""

import asyncio
import json
import logging
from datetime import UTC, date, datetime

import httpx
import pytest
import pytest_asyncio
import respx
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, select, text

from kaghaz.api.main import create_app
from kaghaz.config import Settings
from kaghaz.db import Document, Reminder, make_sessionmaker
from kaghaz.reminders import (
    DiscordNotifier,
    NotifierRateLimited,
    NotifierRejected,
    NotifierUnavailable,
    run_tick,
)
from kaghaz.reminders.planner import (
    KARACHI,
    message_text,
    plan_send_dates,
    today_in_karachi,
)
from kaghaz.reminders.service import plan_new_documents

from .conftest import ALEMBIC_INI, TASK_ID

DISCORD = "https://discord.test"
SECRET = "SECRETTOKEN-abc123xyz"
HOOK_PATH = f"/api/webhooks/123456789012/{SECRET}"
HOOK_URL = DISCORD + HOOK_PATH
DUE = date(2026, 12, 15)


def pkt(day: int, hour: int = 0, minute: int = 0, month: int = 12) -> datetime:
    """A moment on the Karachi clock (December 2026 unless said otherwise)."""
    return datetime(2026, month, day, hour, minute, tzinfo=KARACHI)


def entry(value, evidence=True):
    return {
        "value": value,
        "evidence": {"page": 1, "quote": str(value)} if evidence else None,
        "missing_reason": None if value is not None else "not printed",
    }


def bill_fields(due="2026-12-15", **extra):
    fields = {
        "company": entry("SYNTHCO"),
        "billing_month": entry("2026-11-01"),
        "amount_within_due_date": entry("12345.50"),
        "due_date": entry(due) if due else entry(None, evidence=False),
    }
    fields.update(extra)
    return fields


@pytest.fixture
def hook_settings(settings) -> Settings:
    return settings.model_copy(
        update={
            "discord_webhook_url": SecretStr(HOOK_URL),
            "reminder_retry_seconds": 300,
            "reminder_max_attempts": 5,
        }
    )


@pytest.fixture
def sessions(settings):
    return make_sessionmaker(settings.database_url)


@pytest.fixture
def discord():
    with respx.mock(base_url=DISCORD, assert_all_called=False) as router:
        router.post(HOOK_PATH, name="hook").respond(204)
        yield router


@pytest_asyncio.fixture
async def notifier():
    notifier = DiscordNotifier(HOOK_URL)
    yield notifier
    await notifier.aclose()


def add_document(sessions, fields=None, status="ready"):
    with sessions.begin() as session:
        document = Document(
            paperless_task_id=TASK_ID,
            # paperless_id is unique per document.
            paperless_id=42 + session.query(Document).count(),
            status=status,
            fields=bill_fields() if fields is None else fields,
        )
        session.add(document)
    return document.id


def reminders(sessions):
    with sessions() as session:
        return session.scalars(select(Reminder).order_by(Reminder.send_on)).all()


def sent_texts(discord):
    return [json.loads(call.request.content)["content"] for call in discord["hook"].calls]


# --- planning rules -------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (pkt(1), [date(2026, 12, 12), DUE]),
        (pkt(12, 8, 59), [date(2026, 12, 12), DUE]),
        (pkt(12, 9, 0), [date(2026, 12, 12), DUE]),  # exactly 09:00 is not past
        (pkt(12, 9, 1), [DUE]),  # the 3-day moment has passed
        (pkt(14), [DUE]),
        (pkt(15, 8, 59), [DUE]),  # due today, before 09:00
        (pkt(15, 9, 1), []),  # due today, after 09:00
        (pkt(16), []),
    ],
)
def test_plan_send_dates(now, expected):
    assert plan_send_dates(DUE, now, [3, 0]) == expected


def test_plan_send_dates_follow_the_configured_days():
    assert plan_send_dates(DUE, pkt(1), [7, 1]) == [date(2026, 12, 8), date(2026, 12, 14)]


@pytest.mark.parametrize(
    ("now_utc", "today", "expected"),
    [
        # 00:30 on the 15th in Karachi is still the 14th in UTC.
        (datetime(2026, 12, 14, 19, 30, tzinfo=UTC), date(2026, 12, 15), [DUE]),
        (datetime(2026, 12, 15, 3, 59, tzinfo=UTC), date(2026, 12, 15), [DUE]),  # 08:59
        (datetime(2026, 12, 15, 4, 1, tzinfo=UTC), date(2026, 12, 15), []),  # 09:01
        # 01:00 on the 16th in Karachi is still the 15th in UTC: already overdue.
        (datetime(2026, 12, 15, 20, 0, tzinfo=UTC), date(2026, 12, 16), []),
    ],
)
def test_time_zone_across_utc_midnight(now_utc, today, expected):
    assert today_in_karachi(now_utc) == today
    assert plan_send_dates(DUE, now_utc, [0]) == expected


def test_days_are_validated(settings, monkeypatch):
    assert Settings(_env_file=None, reminder_days=[0, 3, 3]).reminder_days == [3, 0]
    with pytest.raises(ValueError, match="negative"):
        Settings(_env_file=None, reminder_days=[-1])
    # From the environment the list is JSON.
    monkeypatch.setenv("REMINDER_DAYS", "[7,1]")
    assert Settings(_env_file=None).reminder_days == [7, 1]


@pytest.mark.parametrize("name", ["reminder_tick_seconds", "reminder_max_attempts"])
def test_zero_tick_or_attempts_are_refused(name):
    with pytest.raises(ValueError, match=name):
        Settings(_env_file=None, **{name: 0})


# --- planning documents -----------------------------------------------------


def test_ready_documents_get_reminders(sessions, hook_settings):
    document_id = add_document(sessions)
    plan_new_documents(sessions, hook_settings, pkt(1))
    rows = reminders(sessions)
    assert [(r.document_id, r.due_date, r.send_on, r.sent_at) for r in rows] == [
        (document_id, DUE, date(2026, 12, 12), None),
        (document_id, DUE, DUE, None),
    ]


def test_documents_still_processing_are_left_alone(sessions, hook_settings):
    add_document(sessions, status="processing")
    plan_new_documents(sessions, hook_settings, pkt(1))
    assert reminders(sessions) == []


def test_planning_twice_makes_no_duplicates(sessions, hook_settings):
    add_document(sessions)
    plan_new_documents(sessions, hook_settings, pkt(1))
    # A restart in the middle of planning: the document is looked at again.
    with sessions.begin() as session:
        session.execute(text("UPDATE documents SET reminders_planned = 0"))
    plan_new_documents(sessions, hook_settings, pkt(2))
    assert len(reminders(sessions)) == 2


@pytest.mark.parametrize(
    "fields",
    [
        bill_fields(due=None),  # missing
        bill_fields(due_date=entry("2026-12-15", evidence=False)),  # unreadable: no evidence
        bill_fields(due_date=entry("soon")),  # unparseable
        bill_fields(due_date=entry("2026-13-45")),
        bill_fields(due_date=entry(20261215)),
        {},
        None,
    ],
)
def test_no_usable_due_date_plans_nothing(sessions, hook_settings, caplog, fields):
    caplog.set_level(logging.DEBUG)
    document_id = add_document(sessions, fields={} if fields is None else fields)
    if fields is None:
        with sessions.begin() as session:
            session.get_one(Document, document_id).fields = None
    plan_new_documents(sessions, hook_settings, pkt(1))
    assert reminders(sessions) == []
    with sessions() as session:
        assert session.get_one(Document, document_id).reminders_planned is True
    assert "soon" not in caplog.text


# --- delivery ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_reminder_is_sent_once_and_marked(sessions, hook_settings, notifier, discord):
    add_document(sessions)
    await run_tick(sessions, hook_settings, notifier, pkt(12, 9, 0))
    assert len(sent_texts(discord)) == 1
    first, second = reminders(sessions)
    assert first.sent_at is not None and second.sent_at is None
    request = json.loads(discord["hook"].calls.last.request.content)
    assert request["allowed_mentions"] == {"parse": []}
    # Same moment, later ticks, even a restart: nothing more goes out.
    for _ in range(3):
        await run_tick(sessions, hook_settings, notifier, pkt(12, 9, 5))
    assert len(sent_texts(discord)) == 1
    # The day itself.
    await run_tick(sessions, hook_settings, notifier, pkt(15, 9, 0))
    assert len(sent_texts(discord)) == 2
    assert all(r.sent_at is not None for r in reminders(sessions))


@pytest.mark.asyncio
async def test_nothing_goes_out_before_nine(sessions, hook_settings, notifier, discord):
    add_document(sessions)
    await run_tick(sessions, hook_settings, notifier, pkt(12, 8, 59))
    assert len(reminders(sessions)) == 2
    assert not discord["hook"].called


@pytest.mark.asyncio
async def test_concurrent_ticks_do_not_send_the_same_reminder(sessions, hook_settings):
    add_document(sessions)
    now = pkt(12, 9, 0)
    settings = hook_settings.model_copy(update={"reminder_retry_seconds": 0})
    started = asyncio.Event()
    finish = asyncio.Event()
    messages = []

    class SlowNotifier:
        async def send(self, text):
            messages.append(text)
            started.set()
            await finish.wait()

    notifier = SlowNotifier()
    first = asyncio.create_task(run_tick(sessions, settings, notifier, now))
    try:
        await asyncio.wait_for(started.wait(), timeout=2)
        await asyncio.wait_for(run_tick(sessions, settings, notifier, now), timeout=2)
    finally:
        finish.set()
        await first
    assert len(messages) == 1


@pytest.mark.asyncio
async def test_message_text(sessions, hook_settings, notifier, discord):
    document_id = add_document(sessions)
    await run_tick(sessions, hook_settings, notifier, pkt(12, 9, 0))
    expected = (
        "SYNTHCO bill for November 2026 is due in 3 days.\n"
        "Last date: 15 December 2026\n"
        "Amount: Rs 12,345.50\n"
        f"Details: /documents/{document_id}"
    )
    assert sent_texts(discord) == [expected]
    await run_tick(sessions, hook_settings, notifier, pkt(15, 9, 0))
    assert sent_texts(discord)[1].startswith("SYNTHCO bill for November 2026 is due today.")


def test_message_text_treats_the_bill_as_untrusted():
    fields = bill_fields(company=entry("A\nB\x07 @everyone " + "x" * 200))
    body = message_text(1, fields, DUE, DUE)
    first = body.splitlines()[0]
    assert "\x07" not in body and len(first) < 80 and body.count("\n") == 3


def test_message_text_skips_what_was_not_read():
    fields = {"due_date": entry("2026-12-15"), "amount_within_due_date": entry(None, False)}
    assert message_text(7, fields, DUE, DUE) == (
        "Your bill is due today.\nLast date: 15 December 2026\nDetails: /documents/7"
    )


@pytest.mark.asyncio
async def test_failed_send_stays_unsent_and_is_retried(sessions, hook_settings, notifier, discord):
    add_document(sessions, bill_fields())
    discord["hook"].respond(500)
    await run_tick(sessions, hook_settings, notifier, pkt(12, 9, 0))
    [first, _] = reminders(sessions)
    assert (first.sent_at, first.attempts) == (None, 1)
    # Not hammered: nothing before the retry gap has passed.
    await run_tick(sessions, hook_settings, notifier, pkt(12, 9, 2))
    assert len(sent_texts(discord)) == 1
    discord["hook"].respond(204)
    await run_tick(sessions, hook_settings, notifier, pkt(12, 9, 6))
    [first, _] = reminders(sessions)
    assert first.sent_at is not None and first.attempts == 2


@pytest.mark.asyncio
async def test_unreachable_discord_is_a_failed_attempt(sessions, hook_settings, notifier, discord):
    add_document(sessions)
    discord["hook"].mock(side_effect=httpx.ConnectError(f"cannot reach {HOOK_URL}"))
    await run_tick(sessions, hook_settings, notifier, pkt(12, 9, 0))
    assert [(r.sent_at, r.attempts) for r in reminders(sessions)] == [(None, 1), (None, 0)]


@pytest.mark.asyncio
async def test_retries_stop_at_the_cap(sessions, hook_settings, notifier, discord, caplog):
    caplog.set_level(logging.INFO)
    add_document(sessions)
    discord["hook"].respond(500)
    for minute in range(0, 60, 6):
        await run_tick(sessions, hook_settings, notifier, pkt(12, 9, minute))
    [first, _] = reminders(sessions)
    assert (first.sent_at, first.attempts) == (None, 5)
    assert len(sent_texts(discord)) == 5
    assert "gave up" in caplog.text


@pytest.mark.asyncio
async def test_rate_limit_is_honoured_and_counts(sessions, hook_settings, notifier, discord):
    add_document(sessions)
    discord["hook"].respond(429, json={"message": "slow down", "retry_after": 900.0})
    await run_tick(sessions, hook_settings, notifier, pkt(12, 9, 0))
    # The normal gap (5 minutes) has passed, Discord's 15 minutes has not.
    await run_tick(sessions, hook_settings, notifier, pkt(12, 9, 10))
    assert len(sent_texts(discord)) == 1
    discord["hook"].respond(204)
    await run_tick(sessions, hook_settings, notifier, pkt(12, 9, 16))
    [first, _] = reminders(sessions)
    assert first.sent_at is not None and first.attempts == 2


@pytest.mark.asyncio
async def test_restart_does_not_double_send(sessions, hook_settings, discord, settings):
    add_document(sessions)
    first = DiscordNotifier(HOOK_URL)
    await run_tick(sessions, hook_settings, first, pkt(12, 9, 0))
    await first.aclose()
    # A new process: new session factory, new notifier, same database.
    second = DiscordNotifier(HOOK_URL)
    await run_tick(make_sessionmaker(settings.database_url), hook_settings, second, pkt(12, 9, 1))
    await second.aclose()
    assert len(sent_texts(discord)) == 1


@pytest.mark.asyncio
async def test_crash_after_claiming_still_uses_an_attempt(sessions, hook_settings, notifier):
    add_document(sessions)

    class Dies:
        async def send(self, text):
            raise RuntimeError(f"boom {text}")

    await run_tick(sessions, hook_settings, Dies(), pkt(12, 9, 0))
    assert [(r.sent_at, r.attempts) for r in reminders(sessions)] == [(None, 1), (None, 0)]


@pytest.mark.asyncio
async def test_without_a_webhook_nothing_is_sent(sessions, settings, discord):
    add_document(sessions)
    await run_tick(sessions, settings, None, pkt(12, 8, 0))
    await run_tick(sessions, settings, None, pkt(12, 9, 30))
    assert not discord["hook"].called
    # Planned and visible, but untouched: they are sent once a webhook is set.
    assert [(r.sent_at, r.attempts) for r in reminders(sessions)] == [(None, 0), (None, 0)]


@pytest.mark.asyncio
async def test_overdue_reminders_are_not_sent(sessions, hook_settings, notifier, discord):
    add_document(sessions)
    await run_tick(sessions, hook_settings, None, pkt(1))  # planned while Discord was off
    await run_tick(sessions, hook_settings, notifier, pkt(16, 10, 0))
    assert not discord["hook"].called


@pytest.mark.asyncio
async def test_karachi_date_decides_whether_a_reminder_is_overdue(
    sessions, hook_settings, notifier, discord
):
    add_document(sessions)
    await run_tick(sessions, hook_settings, None, pkt(1))
    # 20:00 UTC on the 15th is 01:00 on the 16th in Karachi: the bill is overdue,
    # although the UTC calendar date is still the due date.
    await run_tick(sessions, hook_settings, notifier, datetime(2026, 12, 15, 20, 0, tzinfo=UTC))
    assert not discord["hook"].called
    # 04:01 UTC on the 15th is 09:01 in Karachi: the day's reminder goes out, even
    # though the UTC clock has not reached 09:00. (The earlier, never-sent 3-day
    # reminder is still due and goes with it; both count the days from today.)
    await run_tick(sessions, hook_settings, notifier, datetime(2026, 12, 15, 4, 1, tzinfo=UTC))
    assert len(sent_texts(discord)) == 2
    assert all("is due today." in body for body in sent_texts(discord))


@pytest.mark.asyncio
async def test_late_but_not_overdue_reminder_is_still_sent(sessions, hook_settings, notifier, discord):
    add_document(sessions)
    await run_tick(sessions, hook_settings, None, pkt(1))
    await run_tick(sessions, hook_settings, notifier, pkt(13, 10, 0))  # server was down on the 12th
    [text_] = sent_texts(discord)
    assert text_.startswith("SYNTHCO bill for November 2026 is due in 2 days.")


@pytest.mark.asyncio
async def test_one_failing_document_does_not_stop_the_rest(sessions, hook_settings, notifier, discord):
    add_document(sessions, bill_fields())
    add_document(sessions, bill_fields())
    discord["hook"].side_effect = [httpx.Response(500), httpx.Response(204)]
    await run_tick(sessions, hook_settings, notifier, pkt(12, 9, 0))
    sent = [r.sent_at is not None for r in reminders(sessions)]
    assert sent.count(True) == 1 and len(sent_texts(discord)) == 2


# --- the notifier itself ------------------------------------------------------


@pytest.mark.asyncio
async def test_long_text_is_cut_to_discords_limit(notifier, discord):
    await notifier.send("x" * 5000)
    assert len(sent_texts(discord)[0]) == 2000


@pytest.mark.asyncio
async def test_errors_are_typed_and_never_contain_the_url(notifier, discord):
    discord["hook"].respond(404)
    with pytest.raises(NotifierRejected) as rejected:
        await notifier.send("hi")
    assert rejected.value.status_code == 404

    discord["hook"].respond(429, headers={"retry-after": "7"})
    with pytest.raises(NotifierRateLimited) as limited:
        await notifier.send("hi")
    assert limited.value.retry_after == 7

    discord["hook"].respond(429, json={"retry_after": 10**9})
    with pytest.raises(NotifierRateLimited) as huge:
        await notifier.send("hi")
    assert huge.value.retry_after == 3600

    discord["hook"].mock(side_effect=httpx.ConnectError(f"cannot reach {HOOK_URL}"))
    with pytest.raises(NotifierUnavailable) as down:
        await notifier.send("hi")
    for error in (rejected.value, limited.value, down.value):
        assert SECRET not in str(error) and SECRET not in repr(error)
    assert down.value.__cause__ is None and down.value.__suppress_context__


@pytest.mark.asyncio
async def test_a_broken_url_is_unavailable_not_a_crash_with_the_url():
    broken = DiscordNotifier(f"ht!tp://bad host/{SECRET}")
    with pytest.raises(NotifierUnavailable) as caught:
        await broken.send("hi")
    assert SECRET not in str(caught.value)
    await broken.aclose()


@pytest.mark.asyncio
async def test_secrets_and_message_text_stay_out_of_logs(
    sessions, hook_settings, notifier, discord, caplog
):
    caplog.set_level(logging.DEBUG)
    add_document(sessions)
    await run_tick(sessions, hook_settings, notifier, pkt(12, 9, 0))  # delivered
    discord["hook"].respond(500)
    await run_tick(sessions, hook_settings, notifier, pkt(15, 9, 0))  # failed
    discord["hook"].mock(side_effect=httpx.ConnectError(f"cannot reach {HOOK_URL}"))
    await run_tick(sessions, hook_settings, notifier, pkt(15, 9, 10))  # unreachable
    # The request line that carries the URL really was logged (and redacted).
    assert "HTTP Request: POST" in caplog.text
    for marker in (SECRET, "123456789012", "SYNTHCO", "12,345.50", "12345.50", "December", "/api/webhooks"):
        assert marker not in caplog.text, marker


# --- the app ------------------------------------------------------------------


def test_reminders_endpoint(settings, sessions, hook_settings, discord):
    add_document(sessions)
    now = pkt(12, 9, 0)
    with TestClient(
        create_app(hook_settings, clock=lambda: now), headers={"Authorization": "Bearer api-token"}
    ) as client:
        for _ in range(200):
            body = client.get("/reminders").json()
            if body and body[0]["sent"]:
                break
            client.portal.call(asyncio.sleep, 0.01)
        assert client.get("/reminders", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert body == [
        {"id": 1, "document_id": 1, "send_on": "2026-12-12", "sent": True},
        {"id": 2, "document_id": 1, "send_on": "2026-12-15", "sent": False},
    ]
    assert len(sent_texts(discord)) == 1


def test_app_starts_without_a_webhook_and_lists_reminders(settings, sessions, discord):
    add_document(sessions)
    now = pkt(12, 9, 0)
    with TestClient(
        create_app(settings, clock=lambda: now), headers={"Authorization": "Bearer api-token"}
    ) as client:
        for _ in range(200):
            body = client.get("/reminders").json()
            if body:
                break
            client.portal.call(asyncio.sleep, 0.01)
    assert [r["sent"] for r in body] == [False, False]
    assert not discord["hook"].called


def test_scheduler_keeps_running_after_a_bad_tick(settings, sessions, monkeypatch, discord, caplog):
    caplog.set_level(logging.ERROR)
    calls = []

    async def flaky(sessions_, settings_, notifier_, now_):
        calls.append(1)
        raise RuntimeError("SECRETTEXT")

    monkeypatch.setattr("kaghaz.reminders.service.run_tick", flaky)
    fast = settings.model_copy(update={"reminder_tick_seconds": 0.01})
    with TestClient(create_app(fast), headers={"Authorization": "Bearer api-token"}) as client:
        for _ in range(200):
            if len(calls) >= 3:
                break
            client.portal.call(asyncio.sleep, 0.01)
    assert len(calls) >= 3
    assert "RuntimeError" in caplog.text and "SECRETTEXT" not in caplog.text


def test_migration_0004_keeps_existing_rows(tmp_path):
    url = f"sqlite:///{tmp_path}/old.sqlite3"
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "0003")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO documents (paperless_task_id, status, created_at) "
                "VALUES ('t', 'ready', '2026-12-09 00:00:00')"
            )
        )
    command.upgrade(config, "head")
    with engine.connect() as connection:
        row = connection.execute(text("SELECT status, reminders_planned FROM documents")).one()
        assert tuple(row) == ("ready", 0)
        assert connection.execute(text("SELECT count(*) FROM reminders")).scalar() == 0
    command.downgrade(config, "0003")


def test_one_reminder_per_document_and_day_in_the_database(sessions, settings):
    document_id = add_document(sessions)
    with pytest.raises(Exception, match="UNIQUE"), sessions.begin() as session:
        for _ in range(2):
            session.add(Reminder(document_id=document_id, due_date=DUE, send_on=DUE))
            session.flush()
