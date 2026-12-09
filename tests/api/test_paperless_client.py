import json

import pytest
import pytest_asyncio

from kaghaz.paperless import PaperlessClient, PaperlessHTTPError

from .conftest import PAPERLESS


@pytest_asyncio.fixture
async def api():
    client = PaperlessClient(PAPERLESS, "t")
    yield client
    await client.aclose()


@pytest.mark.asyncio
async def test_get_document_and_download_original(api, paperless):
    paperless.get("/api/documents/5/").respond(json={"id": 5, "content": "synthetic text"})
    download = paperless.get("/api/documents/5/download/", params={"original": "true"}).respond(
        content=b"bytes", headers={"content-type": "image/png"}
    )
    assert (await api.get_document(5)).content == "synthetic text"
    file = await api.download(5)
    assert (file.content, file.content_type) == (b"bytes", "image/png")
    assert download.calls.last.request.headers["accept"] == "application/json; version=10"


@pytest.mark.asyncio
async def test_set_custom_fields_keeps_other_fields(api, paperless):
    paperless.get("/api/documents/5/").respond(
        json={"id": 5, "custom_fields": [{"field": 1, "value": "a"}, {"field": 2, "value": "b"}]}
    )
    patch = paperless.patch("/api/documents/5/").respond(json={})
    await api.set_custom_fields(5, {2: "new", 3: "c"})
    assert json.loads(patch.calls.last.request.content)["custom_fields"] == [
        {"field": 1, "value": "a"},
        {"field": 2, "value": "new"},
        {"field": 3, "value": "c"},
    ]


@pytest.mark.asyncio
async def test_http_error_carries_no_body(api, paperless):
    paperless.get("/api/documents/5/").respond(404, text="secret body")
    with pytest.raises(PaperlessHTTPError) as caught:
        await api.get_document(5)
    assert caught.value.status_code == 404
    assert "secret" not in str(caught.value)
