import base64
import json

import pytest
from conftest import FakeClient, reply
from pdfs import image_bytes, make_pdf

from kaghaz.extract import RenderError, extract_document
from kaghaz.schemas.gas import GasBill


def sent(client):
    content = client.calls[0]["messages"][0]["content"]
    images = [b for b in content if b["type"] == "image"]
    texts = [b["text"] for b in content if b["type"] == "text"]
    return images, texts


def test_pdf_pages_and_ocr_text_reach_the_model(wire):
    client = FakeClient(reply(json.dumps(wire)))
    result = extract_document(
        make_pdf((200, 300), (200, 300)), "application/pdf", "OCR-TEXT-MARKER", client=client
    )
    bill = result.bill
    assert result.skipped == 0
    images, texts = sent(client)
    assert len(images) == 2
    assert all(i["source"]["media_type"] == "image/png" for i in images)
    assert any("OCR-TEXT-MARKER" in t for t in texts)
    assert bill.company.value == "LESCO"
    assert bill.company.evidence.page == 1


def test_skipped_pages_reach_the_caller(wire):
    client = FakeClient(reply(json.dumps(wire)))
    result = extract_document(
        make_pdf(*[(200, 200)] * 6), "application/pdf", "ocr", client=client
    )
    images, _ = sent(client)
    assert len(images) == 4
    assert result.skipped == 2
    assert result.bill.company.value == "LESCO"


@pytest.mark.parametrize(
    ("fmt", "content_type"),
    [("PNG", "image/png"), ("JPEG", "image/jpeg"), ("JPEG", "Image/JPEG; charset=binary")],
)
def test_images_go_in_as_one_page(wire, fmt, content_type):
    client = FakeClient(reply(json.dumps(wire)))
    result = extract_document(image_bytes(fmt), content_type, "ocr", client=client)
    assert result.skipped == 0
    images, _ = sent(client)
    assert len(images) == 1
    assert base64.b64decode(images[0]["source"]["data"]).startswith(b"\x89PNG")


@pytest.mark.parametrize("content_type", ["text/plain", "image/gif", "application/octet-stream", ""])
def test_other_types_raise_before_any_llm_call(content_type):
    client = FakeClient()
    with pytest.raises(ValueError):
        extract_document(b"x", content_type, "ocr", client=client)
    assert client.calls == []


def test_render_errors_stop_before_any_llm_call():
    client = FakeClient()
    with pytest.raises(RenderError):
        extract_document(b"not a pdf", "application/pdf", "ocr", client=client)
    assert client.calls == []


def test_a_document_without_readable_bill_fields_fails_extraction(wire):
    empty = {key: {**field, "value": "", "page": 0, "quote": ""} for key, field in wire.items()}
    client = FakeClient(reply(json.dumps(empty)))
    with pytest.raises(ValueError, match="no electricity bill fields"):
        extract_document(image_bytes("PNG"), "image/png", "", client=client)


def test_gas_wire_fields_are_parsed_without_unit_conversion():
    empty = {"value": "", "quote": "", "page": 0, "missing_reason": "unreadable", "not_printed": False}
    wire = {name: empty for name in GasBill.model_fields}
    wire["energy_mmbtu"] = {
        **empty, "value": "0.5400", "quote": "Consumption (MMBTU) 0.5400", "page": 1,
        "missing_reason": "",
    }
    client = FakeClient(reply(json.dumps(wire)))
    result = extract_document(image_bytes("PNG"), "image/png", "", client=client, document_type="gas_bill")
    assert isinstance(result.bill, GasBill)
    assert str(result.bill.energy_mmbtu.value) == "0.5400"
    assert any("SNGPL or SSGC" in entry for entry in sent(client)[1])


def test_nothing_is_logged(wire, caplog):
    import logging

    caplog.set_level(logging.DEBUG)
    client = FakeClient(reply(json.dumps(wire)))
    extract_document(make_pdf((200, 200)), "application/pdf", "OCR-TEXT-MARKER", client=client)
    assert "OCR-TEXT-MARKER" not in caplog.text
    assert "LESCO" not in caplog.text
