from datetime import UTC, date, datetime

from sqlalchemy import select

from kaghaz.api import main
from kaghaz.db import Document, Reminder, make_sessionmaker
from kaghaz.extract.questions import Answer, Citation
from kaghaz.reminders.planner import due_events
from kaghaz.reminders.service import plan_new_documents
from kaghaz.schemas.household import BankStatement, RentAgreement

from .conftest import TASK_ID
from .test_documents import PDF, stored


def present(value: str) -> dict:
    return {"value": value, "evidence": {"page": 1, "quote": value}}


def test_rent_renewal_and_monthly_due_dates_are_independent():
    fields = {
        "start_date": present("2027-01-01"),
        "end_date": present("2027-03-31"),
        "rent_payment_day": present("31"),
    }
    events = due_events("rent_agreement", fields, date(2027, 1, 1))
    assert events == [
        ("renewal", date(2027, 3, 31)),
        ("rent", date(2027, 1, 31)),
        ("rent", date(2027, 3, 31)),
    ]


def test_rent_questions_use_the_agreement_ocr(client, settings, paperless, monkeypatch):
    with make_sessionmaker(settings.database_url).begin() as session:
        session.add(Document(
            paperless_id=42, paperless_task_id=TASK_ID, type="rent_agreement", status="ready",
        ))
    paperless["document"].respond(json={"id": 42, "content": "The notice period is thirty days."})

    def fake_answer(text, question, **kwargs):
        assert text == "The notice period is thirty days."
        assert question == "What is the notice period?"
        return Answer(answer="نوٹس کی مدت تیس دن ہے۔", citations=[Citation(excerpt=1, quote=text)])

    monkeypatch.setattr(main, "answer_question", fake_answer)
    response = client.post("/documents/1/questions", json={"question": "What is the notice period?"})
    assert response.status_code == 200
    assert response.json()["citations"][0]["quote"] == "The notice period is thirty days."
    assert client.post("/documents/999/questions", json={"question": "Renewal?"}).status_code == 404
    assert client.post("/documents/1/questions", json={"question": "  "}).status_code == 422


def test_rent_agreement_upload_can_schedule_rent_and_renewal_for_the_same_date(client, settings, extraction):
    fields = {"start_date": "2027-01-01", "end_date": "2027-01-05", "rent_payment_day": "5", "rent_amount": "27000"}
    extraction.bill = RentAgreement.model_validate({
        name: present(fields[name]) if name in fields else {"missing_reason": "unreadable"}
        for name in RentAgreement.model_fields
    })
    response = client.post(
        "/documents", files={"file": ("synthetic.pdf", PDF, "application/pdf")},
        data={"document_type": "rent_agreement"},
    )
    document = stored(client, response)
    assert document["type"] == "rent_agreement" and document["status"] == "ready"
    sessions = make_sessionmaker(settings.database_url)
    plan_new_documents(sessions, settings, datetime(2027, 1, 1, tzinfo=UTC))
    with sessions() as session:
        reminders = session.scalars(select(Reminder).where(Reminder.send_on == date(2027, 1, 5))).all()
    assert {reminder.kind for reminder in reminders} == {"rent", "renewal"}


def test_bank_statement_does_not_require_bill_fields(client, extraction):
    extraction.bill = BankStatement.model_validate({
        name: present("1500") if name == "closing_balance" else {"missing_reason": "unreadable"}
        for name in BankStatement.model_fields
    })
    response = client.post(
        "/documents", files={"file": ("synthetic.pdf", PDF, "application/pdf")},
        data={"document_type": "bank_statement"},
    )
    document = stored(client, response)
    assert document["type"] == "bank_statement" and document["status"] == "ready"
    assert document["fields"]["closing_balance"]["value"] == "1500"
