"""A fake Paperless (respx) and a migrated temporary database. No network."""

from pathlib import Path

import httpx
import pytest
import respx
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from kaghaz.api.main import create_app
from kaghaz.config import Settings

PAPERLESS = "http://paperless.test"
TASK_ID = "11111111-2222-3333-4444-555555555555"
ALEMBIC_INI = Path(__file__).parents[2] / "migrations" / "alembic.ini"


def task_page(status=None, **result_data):
    results = []
    if status:
        results = [{"task_id": TASK_ID, "status": status, "result_data": result_data}]
    return httpx.Response(200, json={"count": len(results), "results": results})


@pytest.fixture
def paperless():
    with respx.mock(base_url=PAPERLESS, assert_all_called=False) as router:
        router.post("/api/documents/post_document/", name="upload").respond(json=TASK_ID)
        router.get("/api/tasks/", name="tasks").mock(
            return_value=task_page("success", document_id=42)
        )
        yield router


@pytest.fixture
def settings(tmp_path):
    url = f"sqlite:///{tmp_path}/test.sqlite3"
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    return Settings(
        _env_file=None,
        paperless_url=PAPERLESS,
        paperless_token="paperless-token",
        kaghaz_api_token="api-token",
        database_url=url,
        max_upload_bytes=1024,
        ocr_timeout_seconds=0.2,
        ocr_poll_seconds=0.01,
    )


@pytest.fixture
def client(settings, paperless):
    headers = {"Authorization": "Bearer api-token"}
    with TestClient(create_app(settings), headers=headers) as test_client:
        yield test_client
