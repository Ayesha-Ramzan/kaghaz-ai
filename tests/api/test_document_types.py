"""Document type on upload, gas bills and the previous-month lookup, LLM settings."""

import asyncio
import logging
from datetime import datetime

import anthropic
import httpx2
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, text

from kaghaz.api import gas_history
from kaghaz.api.main import create_app
from kaghaz.db import Document, make_sessionmaker
from kaghaz.extract import NoFieldsRead
from kaghaz.reminders import run_tick
from kaghaz.reminders.planner import KARACHI, message_text
from kaghaz.schemas.gas import GasBill

from .conftest import ALEMBIC_INI, TASK_ID
from .test_documents import PDF, post, stored

HEADERS = {"Authorization": "Bearer api-token"}
ACCOUNT = "1234567890"


def make_gas(**overrides) -> GasBill:
    """A synthetic gas bill; pass None to leave a field unread."""
    printed = {
        "company": "SNGPL",
        "consumer_number": ACCOUNT,
        "billing_month": "JAN 2027",
        "due_date": "2027-01-25",
        "energy_mmbtu": "3",
        "gas_charges": "1000",
        "amount_within_due_date": "1000",
        "amount_after_due_date": "1100",
        "late_payment_surcharge": "100",
    } | overrides
    return GasBill.model_validate(
        {
            name: {"value": printed[name], "evidence": {"page": 1, "quote": printed[name]}}
            if printed.get(name) is not None
            else {"missing_reason": "unreadable"}
            for name in GasBill.model_fields
        }
    )


def add_gas(settings, status="ready", document_type="gas_bill", **overrides) -> int:
    sessions = make_sessionmaker(settings.database_url)
    with sessions.begin() as session:
        document = Document(
            paperless_task_id=TASK_ID,
            paperless_id=100 + session.query(Document).count(),
            type=document_type,
            status=status,
            fields=make_gas(**overrides).model_dump(mode="json"),
        )
        session.add(document)
    return document.id


def post_typed(client, document_type):
    return client.post(
        "/documents",
        files={"file": ("bill.pdf", PDF)},
        data={"document_type": document_type},
    )


def previous_month(document):
    (finding,) = [f for f in document["findings"] if f["code"] == "previous_month"]
    return finding


# --- the type field -------------------------------------------------------


def test_type_defaults_to_electricity(client, extraction):
    response = post(client, PDF)
    assert response.json()["type"] == "electricity_bill"
    assert stored(client, response)["type"] == "electricity_bill"
    assert extraction.options[0]["document_type"] == "electricity_bill"


@pytest.mark.parametrize("document_type", ["electricity_bill", "gas_bill"])
def test_served_types_reach_the_extractor(client, extraction, document_type):
    if document_type == "gas_bill":
        extraction.bill = make_gas()
    response = post_typed(client, document_type)
    assert (response.status_code, response.json()["type"]) == (202, document_type)
    assert stored(client, response)["status"] == "ready"
    assert extraction.options[0]["document_type"] == document_type


@pytest.mark.parametrize(
    "document_type", ["rent_agreement", "bank_statement", "water_bill", "GAS_BILL"]
)
def test_other_types_are_refused_before_anything_is_stored(
    client, paperless, extraction, document_type
):
    assert post_typed(client, document_type).status_code == 422
    assert not paperless["upload"].called
    assert extraction.calls == []
    assert client.get("/documents/1").status_code == 404


def test_type_is_kept_while_processing_and_after_failure(client, extraction):
    extraction.raises = NoFieldsRead("no field of the selected document type could be read")
    document = stored(client, post_typed(client, "gas_bill"))
    assert (document["status"], document["error"]) == ("failed", "extract_failed")
    assert document["type"] == "gas_bill"


def test_resume_after_restart_uses_the_stored_type(settings, paperless, extraction):
    extraction.bill = make_gas()
    with make_sessionmaker(settings.database_url).begin() as session:
        session.add(Document(paperless_task_id=TASK_ID, type="gas_bill"))
    with TestClient(create_app(settings), headers=HEADERS) as client:
        for _ in range(100):
            if client.get("/documents/1").json()["status"] != "processing":
                break
            client.portal.call(asyncio.sleep, 0.01)
    assert extraction.options[0]["document_type"] == "gas_bill"


# --- gas end to end -------------------------------------------------------


def test_gas_bill_fields_and_findings(client, extraction):
    extraction.bill = make_gas()
    document = stored(client, post_typed(client, "gas_bill"))
    assert document["fields"]["energy_mmbtu"]["value"] == "3"
    codes = [f["code"] for f in document["findings"]]
    assert codes == ["components_sum", "late_surcharge", "arrears_present", "previous_month"]


def test_previous_bill_of_the_same_account_is_used(settings, client, extraction):
    add_gas(settings, billing_month="NOV 2026", energy_mmbtu="1")
    wanted = add_gas(settings, billing_month="DEC 2026", energy_mmbtu="2.5", company="Sui Northern")
    # None of these may be picked.
    add_gas(settings, billing_month="DEC 2026", consumer_number="9999999999")
    add_gas(settings, billing_month="DEC 2026", company="SSGC")
    add_gas(settings, billing_month="DEC 2026", status="failed")
    add_gas(settings, billing_month="DEC 2026", document_type="electricity_bill")
    add_gas(settings, billing_month="FEB 2027")
    extraction.bill = make_gas(consumer_number="12345-67890")

    finding = previous_month(stored(client, post_typed(client, "gas_bill")))
    assert finding["status"] == "ok"
    ids = {item["document_id"] for item in finding["evidence"]["items"] if "document_id" in item}
    assert ids == {wanted}


def test_newest_upload_of_the_previous_month_wins(settings, client, extraction):
    add_gas(settings, billing_month="DEC 2026")
    newer = add_gas(settings, billing_month="DEC 2026")
    extraction.bill = make_gas()
    finding = previous_month(stored(client, post_typed(client, "gas_bill")))
    assert newer in {item.get("document_id") for item in finding["evidence"]["items"]}


@pytest.mark.parametrize(
    "overrides",
    [{"consumer_number": "9999999999"}, {"company": "SSGC"}, {"billing_month": "JAN 2027"}],
)
def test_without_an_earlier_bill_of_this_account_it_is_unsure(
    settings, client, extraction, overrides
):
    add_gas(settings, **({"billing_month": "DEC 2026"} | overrides))
    extraction.bill = make_gas()
    finding = previous_month(stored(client, post_typed(client, "gas_bill")))
    assert finding["status"] == "unsure"
    assert finding["evidence"]["items"] == []


@pytest.mark.parametrize(
    "overrides",
    [{"consumer_number": "******7890"}, {"consumer_number": None}, {"billing_month": None}],
)
def test_unidentifiable_account_or_month_is_unsure(settings, client, extraction, overrides):
    add_gas(settings, billing_month="DEC 2026", **{k: v for k, v in overrides.items() if v})
    extraction.bill = make_gas(**overrides)
    finding = previous_month(stored(client, post_typed(client, "gas_bill")))
    assert finding["status"] == "unsure"
    assert finding["evidence"]["items"] == []


def test_a_broken_history_lookup_keeps_the_other_findings(
    client, extraction, monkeypatch, caplog
):
    def boom(*args, **kwargs):
        raise RuntimeError("SECRETVALUE")

    monkeypatch.setattr(gas_history, "compare_with_previous", boom)
    monkeypatch.setattr(gas_history, "_account_key", boom)
    extraction.bill = make_gas()
    document = stored(client, post_typed(client, "gas_bill"))
    assert document["status"] == "ready"
    codes = [f["code"] for f in document["findings"]]
    assert codes == ["components_sum", "late_surcharge", "arrears_present"]
    assert "RuntimeError" in caplog.text and "SECRETVALUE" not in caplog.text


def test_an_unreadable_stored_row_is_skipped(settings, client, extraction, caplog):
    with make_sessionmaker(settings.database_url).begin() as session:
        session.add(
            Document(paperless_task_id=TASK_ID, type="gas_bill", status="ready", fields={"x": 1})
        )
    extraction.bill = make_gas()
    finding = previous_month(stored(client, post_typed(client, "gas_bill")))
    assert finding["status"] == "unsure"
    assert "stored gas fields are unreadable" in caplog.text


def test_no_gas_values_in_logs(settings, client, extraction, caplog):
    caplog.set_level(logging.DEBUG, logger="kaghaz")
    add_gas(settings, billing_month="DEC 2026")
    extraction.bill = make_gas()
    stored(client, post_typed(client, "gas_bill"))
    ours = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("kaghaz"))
    assert ACCOUNT not in ours and "SNGPL" not in ours


@pytest.mark.asyncio
async def test_gas_bills_get_reminders(settings):
    document_id = add_gas(settings)
    sessions = make_sessionmaker(settings.database_url)
    await run_tick(sessions, settings, None, datetime(2027, 1, 1, tzinfo=KARACHI))
    with sessions() as session:
        rows = session.execute(text("SELECT send_on FROM reminders ORDER BY send_on")).all()
        fields = session.get(Document, document_id).fields
    assert [row[0] for row in rows] == ["2027-01-22", "2027-01-25"]
    due = datetime(2027, 1, 25).date()
    assert "Amount: Rs 1,000.00" in message_text(document_id, fields, due, due)


# --- LLM settings from .env -----------------------------------------------


def test_llm_key_and_model_come_from_settings(settings, paperless, extraction, caplog):
    caplog.set_level(logging.DEBUG)
    settings = settings.model_copy(
        update={"anthropic_api_key": SecretStr("sk-SECRETKEY"), "kaghaz_model": "model-x"}
    )
    extraction.raises = RuntimeError("boom")
    with TestClient(create_app(settings), headers=HEADERS) as client:
        document = stored(client, post(client, PDF))
    assert extraction.options[0]["model"] == "model-x"
    assert extraction.options[0]["client"].api_key == "sk-SECRETKEY"
    assert "SECRETKEY" not in caplog.text
    assert "SECRETKEY" not in str(document)
    assert "SECRETKEY" not in repr(settings)


def test_a_rejected_key_never_shows_up(settings, paperless, monkeypatch, caplog):
    """The real extractor and SDK against a 401, so SDK errors and logs are covered."""
    from kaghaz.api import main
    from kaghaz.extract import extract_document

    monkeypatch.setattr(main, "extract_document", extract_document)
    caplog.set_level(logging.DEBUG)
    paperless["download"].respond(content=_png(), headers={"content-type": "image/png"})
    paperless["document"].respond(json={"id": 42, "content": "", "mime_type": "image/png"})
    # The SDK sends through httpx2, which respx does not intercept: without this
    # transport the test would reach the real API.
    calls = []

    def refuse(request):
        calls.append(request)
        return httpx2.Response(401, json={"error": {"message": "bad key sk-SECRETKEY"}})

    real_client = anthropic.Anthropic

    def offline_client(**kwargs):
        http = httpx2.Client(transport=httpx2.MockTransport(refuse))
        return real_client(http_client=http, **kwargs)

    monkeypatch.setattr(main.anthropic, "Anthropic", offline_client)
    settings = settings.model_copy(update={"anthropic_api_key": SecretStr("sk-SECRETKEY")})
    with TestClient(create_app(settings), headers=HEADERS) as client:
        document = stored(client, post(client, PDF))
    assert calls  # otherwise this test proves nothing
    # The key from settings is the credential used, whichever header the SDK picks.
    assert any("sk-SECRETKEY" in value for value in calls[0].headers.values())
    assert document["error"] == "extract_failed"
    assert "SECRETKEY" not in caplog.text


def _png() -> bytes:
    from io import BytesIO

    from PIL import Image

    buffer = BytesIO()
    Image.new("RGB", (4, 4), "white").save(buffer, "PNG")
    return buffer.getvalue()


def test_without_a_key_the_sdk_looks_for_its_own(client, extraction):
    stored(client, post(client, PDF))
    assert extraction.options[0]["client"] is None


# --- migration ------------------------------------------------------------


def test_migration_0005_gives_existing_rows_a_type(tmp_path):
    url = f"sqlite:///{tmp_path}/old.sqlite3"
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "0004")
    engine = create_engine(url)
    with engine.begin() as connection:
        for task, kind, paperless_id in (("a", "NULL", 7), ("b", "'electricity_bill'", 8)):
            connection.execute(
                text(
                    "INSERT INTO documents (paperless_task_id, paperless_id, type, status, "
                    f"created_at) VALUES ('{task}', {paperless_id}, {kind}, 'ready', "
                    "'2026-12-09 00:00:00')"
                )
            )
        connection.execute(
            text(
                "INSERT INTO reminders (document_id, due_date, send_on) "
                "VALUES (1, '2026-12-15', '2026-12-12')"
            )
        )
    command.upgrade(config, "head")
    with engine.connect() as connection:
        types = connection.execute(text("SELECT type FROM documents ORDER BY id")).scalars().all()
        assert types == ["electricity_bill", "electricity_bill"]
        assert connection.execute(text("SELECT count(*) FROM reminders")).scalar() == 1
    # The table was rebuilt: the unique key on paperless_id must have survived.
    with pytest.raises(Exception, match="UNIQUE"), engine.begin() as connection:
        connection.execute(text("UPDATE documents SET paperless_id = 7"))
    command.downgrade(config, "0004")
