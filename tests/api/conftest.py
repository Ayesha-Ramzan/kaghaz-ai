"""A fake Paperless (respx) and a migrated temporary database. No network."""

from pathlib import Path

import httpx
import pytest
import respx
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from kaghaz.api import main
from kaghaz.api.main import create_app
from kaghaz.config import Settings
from kaghaz.extract import DocumentExtraction
from kaghaz.schemas import ElectricityBill

PAPERLESS = "http://paperless.test"
TASK_ID = "11111111-2222-3333-4444-555555555555"
ALEMBIC_INI = Path(__file__).parents[2] / "migrations" / "alembic.ini"


def task_page(status=None, **result_data):
    results = []
    if status:
        results = [{"task_id": TASK_ID, "status": status, "result_data": result_data}]
    return httpx.Response(200, json={"count": len(results), "results": results})


def make_bill(**present: str) -> ElectricityBill:
    """A synthetic bill: two fields present, the rest missing with a reason.

    Keyword arguments add or replace fields; the value doubles as its own quote.
    """
    fields = {name: {"missing_reason": "not on the bill"} for name in ElectricityBill.model_fields}
    fields["company"] = {"value": "SYNTHCO", "evidence": {"page": 1, "quote": "SYNTHCO"}}
    fields["amount_within_due_date"] = {
        "value": "Rs. 12,345.50",
        "evidence": {"page": 1, "quote": "Rs. 12,345.50"},
    }
    for name, value in present.items():
        fields[name] = {"value": value, "evidence": {"page": 1, "quote": value}}
    return ElectricityBill.model_validate(fields)


class FakeExtract:
    """Stands in for extract_document: no LLM, records what it was given."""

    def __init__(self):
        self.calls = []
        self.options = []
        self.raises = None
        self.skipped = 0
        self.debits = ()
        self.bill = make_bill()

    def __call__(self, content, content_type, ocr_text, *, client, model, document_type):
        self.calls.append((content, content_type, ocr_text))
        self.options.append({"client": client, "model": model, "document_type": document_type})
        if self.raises:
            raise self.raises
        return DocumentExtraction(bill=self.bill, skipped=self.skipped, debits=self.debits)


@pytest.fixture(autouse=True)
def extraction(monkeypatch):
    fake = FakeExtract()
    monkeypatch.setattr(main, "extract_document", fake)
    return fake


@pytest.fixture
def paperless():
    with respx.mock(base_url=PAPERLESS, assert_all_called=False) as router:
        router.post("/api/documents/post_document/", name="upload").respond(json=TASK_ID)
        router.get("/api/tasks/", name="tasks").mock(
            return_value=task_page("success", document_id=42)
        )
        router.get("/api/documents/42/", name="document").respond(
            json={"id": 42, "content": "synthetic ocr", "mime_type": "application/pdf"}
        )
        router.get("/api/documents/42/download/", name="download").respond(
            content=b"%PDF-original", headers={"content-type": "application/pdf"}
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
        # Pinned so a developer's exported variables cannot change what tests do.
        anthropic_api_key="",
        kaghaz_model="claude-sonnet-5-5",
        paperless_due_date_field_id=None,
        paperless_amount_field_id=None,
        paperless_type_field_id=None,
        reminder_days=[3, 0],
        renewal_reminder_days=[30, 7, 0],
        max_upload_bytes=1024,
        ocr_timeout_seconds=0.2,
        ocr_poll_seconds=0.01,
    )


@pytest.fixture
def client(settings, paperless):
    headers = {"Authorization": "Bearer api-token"}
    with TestClient(create_app(settings), headers=headers) as test_client:
        yield test_client
