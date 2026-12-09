import asyncio
import logging

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from kaghaz.api.main import create_app
from kaghaz.db import Document, make_sessionmaker
from kaghaz.extract import RenderError
from kaghaz.llm import LLMOutputError, LLMRequestError

from .conftest import ALEMBIC_INI, TASK_ID, task_page
from .test_documents import PDF, post, stored


def test_ready_document_returns_fields(client, paperless, extraction):
    document = stored(client, post(client, PDF))
    assert (document["status"], document["type"]) == ("ready", "electricity_bill")
    assert document["findings"] == []
    assert document["skipped_pages"] == 0
    assert extraction.calls == [(b"%PDF-original", "application/pdf", "synthetic ocr")]
    company = document["fields"]["company"]
    assert company == {
        "value": "SYNTHCO",
        "evidence": {"page": 1, "quote": "SYNTHCO"},
        "missing_reason": None,
    }
    assert document["fields"]["due_date"]["missing_reason"] == "not on the bill"
    assert len(document["fields"]) == 18


def test_money_stays_a_string(client):
    body = client.get(f"/documents/{post(client, PDF).json()['id']}")
    assert '"value":"12345.50"' in body.text.replace(" ", "")
    assert body.json()["fields"]["amount_within_due_date"]["value"] == "12345.50"


def test_skipped_pages_are_returned(client, extraction):
    extraction.skipped = 3
    assert stored(client, post(client, PDF))["skipped_pages"] == 3


def test_fields_are_null_while_processing(client, paperless):
    paperless["tasks"].mock(return_value=task_page("started"))
    response = post(client, PDF)
    assert response.json()["fields"] is None


@pytest.mark.parametrize(
    "problem", [RenderError("x"), ValueError("x"), LLMRequestError("x"), LLMOutputError("x")]
)
def test_extraction_failure(client, extraction, problem):
    extraction.raises = problem
    document = stored(client, post(client, PDF))
    assert (document["status"], document["error"]) == ("failed", "extract_failed")
    assert document["fields"] is None
    # OCR is done, so the Paperless id is kept for the file in Paperless.
    assert document["paperless_id"] == 42


def test_unexpected_extraction_error_is_internal(client, extraction):
    extraction.raises = RuntimeError("x")
    assert stored(client, post(client, PDF))["error"] == "internal_error"


def test_paperless_error_while_downloading(client, paperless):
    paperless["download"].respond(500)
    document = stored(client, post(client, PDF))
    assert (document["status"], document["error"]) == ("failed", "paperless_error")


def test_content_type_falls_back_to_the_download(client, paperless, extraction):
    paperless["document"].respond(json={"id": 42, "content": "t"})
    paperless["download"].respond(content=b"x", headers={"content-type": "image/png"})
    post(client, PDF)
    assert extraction.calls[0][1] == "image/png"


def test_no_document_data_in_logs(client, extraction, caplog):
    caplog.set_level(logging.DEBUG)
    extraction.raises = ValueError("SECRETTEXT 0300-1234567")
    post(client, PDF)
    extraction.raises = RuntimeError("SECRETTEXT 0300-1234567")
    post(client, PDF)
    log = caplog.text
    assert "SECRETTEXT" not in log
    assert "synthetic ocr" not in log
    assert "SYNTHCO" not in log


def test_interrupted_extraction_resumes_without_waiting_for_ocr(settings, paperless, extraction):
    # OCR finished before the restart: the row has its Paperless id. The task
    # endpoint would never finish, so waiting for it again would time out.
    paperless["tasks"].mock(return_value=task_page("started"))
    with make_sessionmaker(settings.database_url).begin() as session:
        session.add(Document(paperless_task_id=TASK_ID, paperless_id=42))
    with TestClient(create_app(settings), headers={"Authorization": "Bearer api-token"}) as client:
        for _ in range(100):
            document = client.get("/documents/1").json()
            if document["status"] != "processing":
                break
            client.portal.call(asyncio.sleep, 0.01)
    assert (document["status"], document["error"]) == ("ready", None)
    assert document["fields"]["company"]["value"] == "SYNTHCO"
    assert not paperless["tasks"].called


def test_migration_keeps_existing_rows(tmp_path):
    url = f"sqlite:///{tmp_path}/old.sqlite3"
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "0001")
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
        row = connection.execute(text("SELECT status, fields, skipped_pages FROM documents")).one()
    assert tuple(row) == ("ready", None, 0)
    command.downgrade(config, "0001")
