"""GET /documents: paging and the per-type summary."""

import logging

import pytest

from kaghaz.db import Document, make_sessionmaker

from .conftest import TASK_ID


def present(value, evidence=True) -> dict:
    return {"value": value, "evidence": {"page": 1, "quote": value} if evidence else None}


# Values that must never appear in the list.
PRIVATE = {
    "consumer_number": present("11 22334 4556677"),
    "reference_number": present("99 88776 6554433"),
    "landlord": present("SYNTHLANDLORD"),
    "tenant": present("SYNTHTENANT 35202-1234567-1"),
}
BILL = PRIVATE | {
    "company": present("LESCO"),
    "billing_month": present("2027-01-01"),
    "due_date": present("2027-01-25"),
    "amount_within_due_date": present("1234.50"),
}


def add(settings, document_type="electricity_bill", fields=None, status="ready", **extra) -> int:
    with make_sessionmaker(settings.database_url).begin() as session:
        document = Document(
            paperless_task_id=TASK_ID,
            type=document_type,
            status=status,
            fields=BILL if fields is None else fields,
            **extra,
        )
        session.add(document)
    return document.id


def page(client, **params):
    response = client.get("/documents", params=params)
    assert response.status_code == 200
    return response.json()


def only_summary(client):
    (item,) = page(client)["items"]
    return item["summary"]


def test_empty(client):
    assert page(client) == {"items": [], "next_cursor": None}


def test_needs_the_token(client):
    assert client.get("/documents", headers={"Authorization": ""}).status_code == 401


def test_newest_first_with_a_cursor(settings, client):
    ids = [add(settings) for _ in range(5)]
    first = page(client, limit=2)
    assert [i["id"] for i in first["items"]] == ids[:2:-1]
    assert first["next_cursor"] == ids[3]
    second = page(client, limit=2, before_id=first["next_cursor"])
    assert [i["id"] for i in second["items"]] == [ids[2], ids[1]]
    last = page(client, limit=2, before_id=second["next_cursor"])
    assert [i["id"] for i in last["items"]] == [ids[0]]
    assert last["next_cursor"] is None


def test_default_page_size_and_exact_fit(settings, client):
    for _ in range(20):
        add(settings)
    assert (len(page(client)["items"]), page(client)["next_cursor"]) == (20, None)
    add(settings)
    assert (len(page(client)["items"]), page(client)["next_cursor"]) == (20, 2)
    assert len(page(client, limit=100)["items"]) == 21


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 101}, {"before_id": 0}, {"before_id": 2**63}, {"before_id": "x"}],
)
def test_bad_paging_values(client, params):
    assert client.get("/documents", params=params).status_code == 422


def test_filters_by_document_type_and_pages_within_it(settings, client):
    electricity = [add(settings) for _ in range(3)]
    add(settings, "gas_bill")
    add(settings, "bank_statement")
    first = page(client, type="electricity_bill", limit=2)
    assert [i["id"] for i in first["items"]] == list(reversed(electricity))[:2]
    assert first["next_cursor"] == electricity[1]
    second = page(client, type="electricity_bill", limit=2, before_id=first["next_cursor"])
    assert [i["id"] for i in second["items"]] == [electricity[0]]
    assert second["next_cursor"] is None
    assert [i["type"] for i in page(client, type="gas_bill")["items"]] == ["gas_bill"]


def test_unknown_type_is_rejected(client):
    assert client.get("/documents", params={"type": "water_bill"}).status_code == 422


@pytest.mark.parametrize("document_type", ["electricity_bill", "gas_bill"])
def test_bill_summary(settings, client, document_type):
    findings = [{"status": s} for s in ("flagged", "ok", "unsure", "flagged")]
    provider = "LESCO" if document_type == "electricity_bill" else "SNGPL"
    add(settings, document_type, fields=BILL | {"company": present(provider)}, findings=findings)
    (item,) = page(client)["items"]
    assert set(item) == {"id", "type", "status", "error", "created_at", "summary"}
    assert item["created_at"].endswith("Z")
    assert item["summary"] == {
        "title": provider,
        "billing_month": "2027-01-01",
        "due_date": "2027-01-25",
        "amount": "1234.50",
        "flagged": 2,
    }


def test_rent_summary(settings, client):
    fields = PRIVATE | {"end_date": present("2027-12-31"), "rent_amount": present("27000")}
    add(settings, "rent_agreement", fields)
    assert only_summary(client) == {
        "title": "Rent agreement",
        "billing_month": None,
        "due_date": "2027-12-31",
        "amount": "27000",
        "flagged": 0,
    }


def test_bank_summary(settings, client):
    fields = {
        "bank_name": present("Habib Bank Limited"),
        "start_date": present("2027-01-01"),
        "closing_balance": present("-500.00"),
    }
    add(settings, "bank_statement", fields)
    assert only_summary(client) == {
        "title": "HBL",
        "billing_month": "2027-01-01",
        "due_date": None,
        "amount": "-500.00",
        "flagged": 0,
    }


def test_values_without_evidence_are_null(settings, client):
    add(settings, fields={name: present(e["value"], evidence=False) for name, e in BILL.items()})
    assert only_summary(client) == {
        "title": None,
        "billing_month": None,
        "due_date": None,
        "amount": None,
        "flagged": 0,
    }


@pytest.mark.parametrize(("status", "error"), [("processing", None), ("failed", "ocr_failed")])
def test_not_ready_rows_have_no_summary(settings, client, status, error):
    add(settings, status=status, error=error)
    (item,) = page(client)["items"]
    assert (item["status"], item["error"], item["summary"]) == (status, error, None)


def test_no_names_or_numbers_in_the_list_and_nothing_logged(settings, client, caplog):
    caplog.set_level(logging.DEBUG, logger="kaghaz")
    add(settings, fields=BILL | {"company": present("SYNTHHOLDER 0123-456789")})
    add(settings, "rent_agreement", PRIVATE)
    add(settings, "bank_statement", {"bank_name": present("SYNTHBANK A/C 0123-4567890123")})
    body = client.get("/documents").text
    for secret in ("SYNTHHOLDER", "SYNTHBANK", "456789", "SYNTHLANDLORD", "SYNTHTENANT", "4556677", "6554433", "35202", "quote"):
        assert secret not in body
    assert not [r for r in caplog.records if r.name.startswith("kaghaz")]
