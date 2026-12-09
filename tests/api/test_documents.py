import asyncio

import httpx
import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from fastapi.testclient import TestClient

from kaghaz.api.main import create_app
from kaghaz.db import Base, Document, make_sessionmaker

from .conftest import TASK_ID, task_page

PDF = b"%PDF-1.7 synthetic"
JPG = b"\xff\xd8\xff synthetic"
PNG = b"\x89PNG\r\n\x1a\n synthetic"


def post(client, content, name="bill.pdf"):
    return client.post("/documents", files={"file": (name, content)})


def stored(client, response):
    return client.get(f"/documents/{response.json()['id']}").json()


def test_health_needs_no_token(client):
    response = client.get("/health", headers={"Authorization": ""})
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("content", [PDF, JPG, PNG])
def test_upload_ok(client, paperless, content):
    response = post(client, content, name="private-name.pdf")
    assert response.status_code == 202
    assert response.json()["status"] == "processing"
    document = stored(client, response)
    assert (document["status"], document["paperless_id"], document["error"]) == ("ready", 42, None)
    assert document["created_at"].endswith("Z")
    sent = paperless["upload"].calls.last.request
    assert sent.headers["authorization"] == "Token paperless-token"
    assert b"private-name" not in sent.content


def test_pending_task_is_polled_until_done(client, paperless):
    paperless["tasks"].mock(
        side_effect=[
            task_page(),
            httpx.ConnectError("down"),
            httpx.Response(503),
            task_page("started"),
            task_page("SUCCESS", document_id=7),
        ]
    )
    assert stored(client, post(client, PDF))["paperless_id"] == 7


@pytest.mark.parametrize(
    ("reply", "error"),
    [
        (task_page("failure", error_message="boom"), "ocr_failed"),
        (task_page("failure", duplicate_of=3), "duplicate"),
        (task_page("started"), "ocr_timeout"),
        (httpx.Response(401), "paperless_error"),
        (httpx.Response(200, text="not json"), "internal_error"),
    ],
)
def test_task_problems_mark_the_document_failed(client, paperless, reply, error):
    paperless["tasks"].mock(return_value=reply)
    document = stored(client, post(client, PDF))
    assert (document["status"], document["error"]) == ("failed", error)
    assert document["paperless_id"] is None


@pytest.mark.parametrize(
    ("content", "status"),
    [
        (b"MZ not a document", 415),
        (b"", 415),
        (PDF + b"x" * 1024, 413),
        (PDF + b"x" * 200_000, 413),
    ],
)
def test_file_rejected(client, paperless, content, status):
    assert post(client, content).status_code == status
    assert not paperless["upload"].called


def test_post_without_content_length_is_refused(client, paperless):
    response = client.post("/documents", content=iter([b"chunk"]))
    assert response.status_code == 411


def test_paperless_down_on_upload(client, paperless):
    paperless["upload"].mock(side_effect=httpx.ConnectError("down"))
    assert post(client, PDF).status_code == 502
    assert client.get("/documents/1").status_code == 404


@pytest.mark.parametrize("header", ["", "Bearer wrong"])
def test_bad_token(client, paperless, header):
    response = client.post(
        "/documents", files={"file": ("a.pdf", PDF)}, headers={"Authorization": header}
    )
    assert response.status_code == 401
    assert client.get("/documents/1", headers={"Authorization": header}).status_code == 401
    assert not paperless["upload"].called


def test_unset_token_fails_closed(settings, paperless):
    settings = settings.model_copy(update={"kaghaz_api_token": type(settings.paperless_token)("")})
    with TestClient(create_app(settings)) as client:
        response = client.get("/documents/1", headers={"Authorization": "Bearer x"})
    assert response.status_code == 503


def test_processing_documents_resume_after_restart(settings, paperless):
    sessions = make_sessionmaker(settings.database_url)
    with sessions.begin() as session:
        session.add(Document(paperless_task_id=TASK_ID))
    with TestClient(create_app(settings), headers={"Authorization": "Bearer api-token"}) as client:
        for _ in range(100):
            document = client.get("/documents/1").json()
            if document["status"] != "processing":
                break
            client.portal.call(asyncio.sleep, 0.01)
    assert (document["status"], document["paperless_id"]) == ("ready", 42)


def test_migration_matches_models(settings):
    engine = make_sessionmaker(settings.database_url).kw["bind"]
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
