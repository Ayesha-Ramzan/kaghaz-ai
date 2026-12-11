"""Rent agreements and bank statements: serving, questions, rent and renewal reminders."""

import logging
from datetime import date, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select, text

from kaghaz.api import main
from kaghaz.db import Document, Reminder, make_sessionmaker
from kaghaz.extract.questions import NOT_FOUND, RentAnswer
from kaghaz.llm import LLMRequestError
from kaghaz.reminders import run_tick
from kaghaz.reminders.planner import (
    KARACHI,
    Lease,
    lease_from_fields,
    message_text,
    rent_due_dates,
)
from kaghaz.reminders.service import plan_new_documents
from kaghaz.schemas.household import BankStatement, Debit, RentAgreement

from .conftest import ALEMBIC_INI, TASK_ID
from .test_documents import PDF, stored

OCR = "synthetic ocr"
QUESTION = "SECRETQUESTION about the notice?"


def present(value: str) -> dict:
    return {"value": value, "evidence": {"page": 1, "quote": value}}


def build(schema, **values):
    return schema.model_validate(
        {
            name: present(values[name]) if name in values else {"missing_reason": "unreadable"}
            for name in schema.model_fields
        }
    )


def lease_values(**overrides) -> dict:
    return {
        "landlord": "SYNTHLANDLORD",
        "tenant": "SYNTHTENANT",
        "rent_amount": "27000",
        "rent_payment_day": "5",
        "start_date": "2027-01-01",
        "end_date": "2027-12-31",
    } | overrides


def lease_fields(**overrides) -> dict:
    values = {k: v for k, v in lease_values(**overrides).items() if v is not None}
    return build(RentAgreement, **values).model_dump(mode="json")


def add(settings, fields=None, document_type="rent_agreement", status="ready") -> int:
    sessions = make_sessionmaker(settings.database_url)
    with sessions.begin() as session:
        document = Document(
            paperless_task_id=TASK_ID,
            paperless_id=42 + session.query(Document).count(),
            type=document_type,
            status=status,
            fields=lease_fields() if fields is None else fields,
        )
        session.add(document)
    return document.id


def pkt(year, month, day, hour=0) -> datetime:
    return datetime(year, month, day, hour, tzinfo=KARACHI)


def plan(settings, now):
    sessions = make_sessionmaker(settings.database_url)
    plan_new_documents(sessions, settings, now)
    with sessions() as session:
        rows = session.scalars(select(Reminder).order_by(Reminder.send_on, Reminder.id)).all()
    return [(r.kind, r.due_date, r.send_on) for r in rows]


def upload(client, document_type):
    return stored(
        client,
        client.post(
            "/documents",
            files={"file": ("synthetic.pdf", PDF)},
            data={"document_type": document_type},
        ),
    )


# --- end to end -----------------------------------------------------------


def test_rent_agreement_is_served(client, extraction):
    extraction.bill = build(RentAgreement, **lease_values())
    document = upload(client, "rent_agreement")
    assert (document["status"], document["type"]) == ("ready", "rent_agreement")
    assert document["fields"]["rent_amount"]["value"] == "27000"
    assert document["findings"] == []
    assert extraction.options[0]["document_type"] == "rent_agreement"


def test_bank_statement_checks_get_the_debit_lines(client, extraction):
    extraction.bill = build(
        BankStatement,
        opening_balance="1000",
        total_credits="500",
        total_debits="300",
        closing_balance="1200",
        total_fees="50",
    )
    extraction.debits = (
        Debit(
            date=date(2027, 1, 3),
            description="SMS FEE",
            amount="50",
            evidence={"page": 1, "quote": "03 Jan SMS FEE 50"},
        ),
    )
    document = upload(client, "bank_statement")
    assert (document["status"], document["type"]) == ("ready", "bank_statement")
    findings = {f["code"]: f for f in document["findings"]}
    assert findings["statement_balance"]["status"] == "ok"
    fees = findings["statement_fees"]
    assert fees["status"] == "ok"
    assert "debit" in {item["field"] for item in fees["evidence"]["items"]}


# --- questions ------------------------------------------------------------


class FakeAnswer:
    def __init__(self):
        self.calls = []
        self.options = []
        self.raises = None
        self.result = RentAnswer(found=True, answer="SECRETANSWER", quotes=["thirty days notice"])

    def __call__(self, ocr_text, question, *, client, model, **options):
        self.calls.append((ocr_text, question, model))
        self.options.append(options)
        if self.raises:
            raise self.raises
        return self.result


@pytest.fixture
def answer(monkeypatch):
    fake = FakeAnswer()
    monkeypatch.setattr(main, "answer_question", fake)
    return fake


def ask(client, document_id, question=QUESTION):
    return client.post(f"/documents/{document_id}/questions", json={"question": question})


def test_question_is_answered_from_the_ocr_text(settings, client, answer):
    response = ask(client, add(settings), f"  {QUESTION}  ")
    assert response.status_code == 200
    assert response.json() == {
        "found": True,
        "answer": "SECRETANSWER",
        "quotes": ["thirty days notice"],
    }
    assert answer.calls == [(OCR, QUESTION, settings.kaghaz_model)]


@pytest.mark.parametrize("document_type", ["electricity_bill", "gas_bill", "rent_agreement", "bank_statement"])
def test_assistant_uses_selected_document_type_and_locale(settings, client, answer, document_type):
    document_id = add(settings, document_type=document_type)
    response = client.post(
        f"/documents/{document_id}/assistant", json={"question": QUESTION, "locale": "en"}
    )
    assert response.status_code == 200
    assert response.json()["quotes"] == ["thirty days notice"]
    assert answer.options == [{"document_type": document_type, "locale": "en"}]


def test_assistant_rejects_a_document_in_processing(settings, client, answer):
    document_id = add(settings, status="processing")
    response = client.post(f"/documents/{document_id}/assistant", json={"question": QUESTION})
    assert response.status_code == 409
    assert not answer.calls


def test_not_found_is_passed_through(settings, client, answer):
    answer.result = RentAnswer(found=False, answer=NOT_FOUND, quotes=[])
    body = ask(client, add(settings)).json()
    assert (body["found"], body["quotes"]) == (False, [])


def test_question_for_unknown_document(client, answer):
    assert ask(client, 99).status_code == 404
    assert answer.calls == []


@pytest.mark.parametrize(
    ("document_type", "status"),
    [("electricity_bill", "ready"), ("rent_agreement", "failed")],
)
def test_question_needs_a_ready_rent_agreement(settings, client, answer, document_type, status):
    document_id = add(settings, document_type=document_type, status=status)
    assert ask(client, document_id).status_code == 409
    assert answer.calls == []


@pytest.mark.parametrize("question", ["", "   ", "x" * 501])
def test_blank_or_long_question(settings, client, answer, question):
    assert ask(client, add(settings), question).status_code == 422
    assert answer.calls == []


def test_question_needs_the_token(settings, client, answer):
    response = client.post(
        f"/documents/{add(settings)}/questions",
        json={"question": "q"},
        headers={"Authorization": ""},
    )
    assert response.status_code == 401


@pytest.mark.parametrize(
    "failure",
    [LLMRequestError("SECRETDETAIL"), ValueError("SECRETDETAIL"), RuntimeError("SECRETDETAIL")],
)
def test_question_failure_has_a_fixed_message(settings, client, answer, caplog, failure):
    answer.raises = failure
    response = ask(client, add(settings))
    assert response.status_code == 502
    assert "SECRET" not in response.text and "SECRET" not in caplog.text


def test_question_when_paperless_is_down(settings, client, paperless, answer):
    paperless["document"].respond(500)
    assert ask(client, add(settings)).status_code == 502
    assert answer.calls == []


def test_question_and_answer_are_not_logged(settings, client, answer, caplog):
    caplog.set_level(logging.DEBUG, logger="kaghaz")
    ask(client, add(settings))
    assert "SECRET" not in caplog.text


# --- rent rules -----------------------------------------------------------


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        # The 31st: the last day of shorter months, leap year included.
        (date(2027, 1, 1), [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31)]),
        (date(2028, 2, 1), [date(2028, 2, 29), date(2028, 3, 31), date(2028, 4, 30)]),
        (date(2027, 11, 30), [date(2027, 11, 30), date(2027, 12, 31), date(2028, 1, 31)]),
    ],
)
def test_rent_dates_across_month_ends(today, expected):
    lease = Lease(date(2026, 1, 1), date(2029, 1, 1), 31)
    assert rent_due_dates(lease, today) == expected


def test_rent_dates_stay_inside_the_lease():
    lease = Lease(date(2027, 1, 10), date(2027, 3, 4), 5)
    assert rent_due_dates(lease, date(2027, 1, 1)) == [date(2027, 2, 5)]


@pytest.mark.parametrize(
    "overrides",
    [
        {"rent_payment_day": None},
        {"start_date": None},
        {"end_date": None},
        {"end_date": "2026-12-31"},  # before the start
    ],
)
def test_incomplete_lease_plans_nothing(settings, overrides):
    add(settings, lease_fields(**overrides))
    assert plan(settings, pkt(2027, 1, 1)) == []


@pytest.mark.parametrize("name", ["rent_payment_day", "start_date", "end_date"])
def test_lease_values_need_evidence(name):
    fields = lease_fields()
    fields[name]["evidence"] = None
    assert lease_from_fields(fields) is None


def test_rent_and_renewal_reminders(settings):
    add(settings, lease_fields(end_date="2027-03-05"))
    rows = plan(settings, pkt(2027, 1, 1))
    assert [r for r in rows if r[0] == "renewal"] == [
        ("renewal", date(2027, 3, 5), date(2027, 2, 3)),
        ("renewal", date(2027, 3, 5), date(2027, 2, 26)),
        ("renewal", date(2027, 3, 5), date(2027, 3, 5)),
    ]
    assert sorted({r[1] for r in rows if r[0] == "rent"}) == [
        date(2027, 1, 5),
        date(2027, 2, 5),
        date(2027, 3, 5),
    ]
    # Rent and renewal on the same day are two reminders.
    assert {r[0] for r in rows if r[2] == date(2027, 3, 5)} == {"rent", "renewal"}


def test_replanning_adds_nothing_and_the_window_rolls_forward(settings):
    add(settings)
    first = plan(settings, pkt(2027, 1, 1))
    assert plan(settings, pkt(2027, 1, 1)) == first
    assert max(r[1] for r in first if r[0] == "rent") == date(2027, 3, 5)
    later = plan(settings, pkt(2027, 2, 1))
    assert set(first) <= set(later)
    assert max(r[1] for r in later if r[0] == "rent") == date(2027, 4, 5)
    assert len(later) == len(set(later))


def test_an_ended_lease_is_not_looked_at_again(settings):
    document_id = add(settings, lease_fields(end_date="2027-01-31"))
    plan(settings, pkt(2027, 1, 1))
    sessions = make_sessionmaker(settings.database_url)
    with sessions() as session:
        assert not session.get(Document, document_id).reminders_planned
    plan(settings, pkt(2027, 2, 1))
    with sessions() as session:
        assert session.get(Document, document_id).reminders_planned


def test_bank_statements_get_no_reminders(settings):
    add(settings, {"due_date": present("2027-01-20")}, document_type="bank_statement")
    assert plan(settings, pkt(2027, 1, 1)) == []


def test_one_broken_document_does_not_stop_planning(settings, monkeypatch, caplog):
    from kaghaz.reminders import service

    add(settings)
    add(settings, {"due_date": present("2027-01-20")}, document_type="electricity_bill")

    def boom(fields):
        raise RuntimeError("SECRETDETAIL")

    monkeypatch.setattr(service, "lease_from_fields", boom)
    assert {r[0] for r in plan(settings, pkt(2027, 1, 1))} == {"bill"}
    assert "RuntimeError" in caplog.text and "SECRETDETAIL" not in caplog.text


def test_rent_messages_have_no_names():
    fields = lease_fields()
    rent = message_text(3, fields, date(2027, 1, 5), date(2027, 1, 2), "rent")
    assert rent == (
        "Your rent is due in 3 days.\nLast date: 5 January 2027\n"
        "Amount: Rs 27,000.00\nDetails: /documents/3"
    )
    renewal = message_text(3, fields, date(2027, 12, 31), date(2027, 12, 31), "renewal")
    assert renewal.startswith("Your rent agreement ends today.")
    assert "End date: 31 December 2027" in renewal
    assert "SYNTH" not in rent + renewal


class FakeNotifier:
    def __init__(self):
        self.texts = []

    async def send(self, text):
        self.texts.append(text)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("now", "starts"),
    [
        (pkt(2027, 1, 5, 9), "Your rent is due today."),
        (pkt(2027, 12, 1, 9), "Your rent agreement ends in 30 days."),
    ],
)
async def test_rent_and_renewal_are_sent_with_their_own_wording(settings, now, starts):
    add(settings)
    sessions = make_sessionmaker(settings.database_url)
    notifier = FakeNotifier()
    # Planned the day before, so the 09:00 reminder exists; then the send tick.
    await run_tick(sessions, settings, None, now - timedelta(days=1))
    await run_tick(sessions, settings, notifier, now)
    await run_tick(sessions, settings, notifier, now)
    assert [t for t in notifier.texts if t.startswith(starts)] == notifier.texts[-1:]
    assert len(notifier.texts) == 1


def test_reminders_list_shows_the_kind(settings, client):
    add(settings)
    plan(settings, pkt(2027, 1, 1))
    body = client.get("/reminders").json()
    assert {row["kind"] for row in body} <= {"rent", "renewal"} and body
    assert set(body[0]) == {"id", "document_id", "kind", "send_on", "sent"}


# --- migration ------------------------------------------------------------


def test_migration_from_0004_keeps_reminders(tmp_path):
    url = f"sqlite:///{tmp_path}/old.sqlite3"
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "0004")
    engine = create_engine(url)
    insert = text(
        "INSERT INTO reminders (document_id, due_date, send_on, attempts, sent_at) "
        "VALUES (1, '2027-01-05', '2027-01-02', 2, '2027-01-02 04:00:00')"
    )
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO documents (paperless_task_id, status, created_at) "
                "VALUES ('t', 'ready', '2027-01-01 00:00:00')"
            )
        )
        connection.execute(insert)
    command.upgrade(config, "head")
    with engine.connect() as connection:
        row = connection.execute(text("SELECT kind, attempts, sent_at FROM reminders")).one()
    assert (row[0], row[1]) == ("bill", 2) and row[2]
    add_kind = text(
        "INSERT INTO reminders (document_id, kind, due_date, send_on) "
        "VALUES (1, :kind, '2027-01-05', '2027-01-02')"
    )
    with engine.begin() as connection:
        connection.execute(add_kind, {"kind": "rent"})
    with pytest.raises(Exception, match="UNIQUE"), engine.begin() as connection:
        connection.execute(add_kind, {"kind": "rent"})
    command.downgrade(config, "0005")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM reminders")).scalar() == 1
    command.upgrade(config, "head")
