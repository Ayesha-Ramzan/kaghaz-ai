"""Optional copy of results into Paperless custom fields."""

import json
import logging

import httpx
import pytest
from fastapi.testclient import TestClient

from kaghaz.api.main import create_app
from kaghaz.config import Settings

from .conftest import make_bill
from .test_document_types import make_gas
from .test_documents import PDF, post, stored

HEADERS = {"Authorization": "Bearer api-token"}
IDS = {
    "paperless_due_date_field_id": 1,
    "paperless_amount_field_id": 2,
    "paperless_type_field_id": 3,
}


@pytest.fixture
def patch_route(paperless):
    paperless["document"].respond(
        json={
            "id": 42,
            "content": "synthetic ocr",
            "mime_type": "application/pdf",
            "custom_fields": [{"field": 9, "value": "kept"}],
        }
    )
    return paperless.patch("/api/documents/42/", name="patch").respond(json={})


def upload(settings, ids=IDS):
    with TestClient(create_app(settings.model_copy(update=ids)), headers=HEADERS) as client:
        return stored(client, post(client, PDF))


def sent_fields(route):
    body = json.loads(route.calls.last.request.content)
    return {item["field"]: item["value"] for item in body["custom_fields"]}


def test_values_are_written_and_other_fields_kept(settings, patch_route, extraction):
    extraction.bill = make_bill(due_date="2026-12-15", amount_within_due_date="Rs. 12,345.5")
    assert upload(settings)["status"] == "ready"
    assert sent_fields(patch_route) == {
        1: "2026-12-15",
        2: "12345.50",
        3: "electricity_bill",
        9: "kept",
    }


def test_gas_bill_due_date_and_amount_are_written(settings, patch_route, extraction):
    extraction.bill = make_gas()
    with TestClient(create_app(settings.model_copy(update=IDS)), headers=HEADERS) as client:
        response = client.post(
            "/documents", files={"file": ("bill.pdf", PDF)}, data={"document_type": "gas_bill"}
        )
        assert stored(client, response)["status"] == "ready"
    assert sent_fields(patch_route) == {1: "2027-01-25", 2: "1000.00", 3: "gas_bill", 9: "kept"}


def test_unread_values_are_not_written(settings, patch_route):
    upload(settings)  # the default bill has no due date
    assert sent_fields(patch_route) == {2: "12345.50", 3: "electricity_bill", 9: "kept"}


def test_only_configured_fields_are_written(settings, patch_route):
    upload(settings, {"paperless_type_field_id": 3})
    assert sent_fields(patch_route) == {3: "electricity_bill", 9: "kept"}


def test_nothing_is_sent_when_unset(settings, patch_route):
    assert upload(settings, {})["status"] == "ready"
    assert not patch_route.called


def test_nothing_is_sent_for_a_failed_document(settings, patch_route, extraction):
    extraction.raises = ValueError("unreadable")
    assert upload(settings)["status"] == "failed"
    assert not patch_route.called


@pytest.mark.parametrize(
    "failure",
    [
        httpx.Response(400, json={"custom_fields": ["SECRETBODY 12345.50"]}),
        httpx.ConnectError("SECRETBODY"),
        RuntimeError("SECRETBODY"),
    ],
)
def test_a_failed_sync_is_logged_by_code_only(settings, patch_route, caplog, failure):
    caplog.set_level(logging.DEBUG, logger="kaghaz")
    if isinstance(failure, httpx.Response):
        patch_route.mock(return_value=failure)
    else:
        patch_route.mock(side_effect=failure)
    document = upload(settings)
    assert (document["status"], document["error"]) == ("ready", None)
    (record,) = [r for r in caplog.records if "field sync failed" in r.getMessage()]
    assert "SECRETBODY" not in caplog.text and "12345" not in record.getMessage()
    assert record.exc_info is None


@pytest.mark.parametrize("name", IDS)
def test_field_ids_must_be_positive_or_unset(name, monkeypatch):
    monkeypatch.setenv(name.upper(), "")
    assert getattr(Settings(_env_file=None), name) is None
    monkeypatch.setenv(name.upper(), "4")
    assert getattr(Settings(_env_file=None), name) == 4
    for bad in ("0", "-1", "abc"):
        monkeypatch.setenv(name.upper(), bad)
        with pytest.raises(ValueError):
            Settings(_env_file=None)
