"""Async client for the Paperless-ngx REST API (API version 10, Paperless-ngx 3.x).

Error messages carry only status codes and ids, never response bodies: Paperless
responses can contain document text, and these errors end up in logs.
"""

import asyncio
from dataclasses import dataclass
from typing import Any

import httpx

# Pinned because v10 changed the shape of /api/tasks/ (paginated, `result_data`).
API_VERSION = 10


class PaperlessError(Exception):
    """Base class for all Paperless failures."""


class PaperlessUnavailable(PaperlessError):
    """Paperless could not be reached."""


class PaperlessHTTPError(PaperlessError):
    def __init__(self, status_code: int):
        super().__init__(f"Paperless returned HTTP {status_code}")
        self.status_code = status_code


class PaperlessTaskFailed(PaperlessError):
    def __init__(self, task_id: str, duplicate_of: int | None = None):
        super().__init__(f"Paperless task {task_id} failed")
        self.task_id = task_id
        self.duplicate_of = duplicate_of


class PaperlessTaskTimeout(PaperlessError):
    def __init__(self, task_id: str):
        super().__init__(f"Paperless task {task_id} did not finish in time")
        self.task_id = task_id


@dataclass(frozen=True)
class PaperlessDocument:
    id: int
    content: str
    mime_type: str | None
    page_count: int | None
    custom_fields: list[dict[str, Any]]


@dataclass(frozen=True)
class DownloadedFile:
    content: bytes
    content_type: str


class PaperlessClient:
    def __init__(self, base_url: str, token: str, *, timeout: float = 30):
        self._http = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers={
                "Authorization": f"Token {token}",
                "Accept": f"application/json; version={API_VERSION}",
            },
            timeout=timeout,
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        try:
            response = await self._http.request(method, url, **kwargs)
        except httpx.TransportError as exc:
            raise PaperlessUnavailable(type(exc).__name__) from exc
        if not response.is_success:
            raise PaperlessHTTPError(response.status_code)
        return response

    async def upload(self, content: bytes, filename: str, content_type: str) -> str:
        """Queue a document for consumption and return the task id."""
        response = await self._request(
            "POST",
            "/api/documents/post_document/",
            files={"document": (filename, content, content_type)},
        )
        return str(response.json())

    async def wait_task(self, task_id: str, *, timeout: float = 300, interval: float = 2) -> int:
        """Poll until the consumption task ends and return the new document id."""
        try:
            async with asyncio.timeout(timeout):
                while True:
                    doc_id = await self._check_task(task_id)
                    if doc_id is not None:
                        return doc_id
                    await asyncio.sleep(interval)
        except TimeoutError as exc:
            raise PaperlessTaskTimeout(task_id) from exc

    async def _check_task(self, task_id: str) -> int | None:
        """Return the document id, or None while the task is still running."""
        try:
            response = await self._request("GET", "/api/tasks/", params={"task_id": task_id})
        except PaperlessUnavailable:
            return None  # a restart of Paperless must not fail a queued document
        except PaperlessHTTPError as exc:
            if exc.status_code >= 500:
                return None
            raise
        results = response.json()["results"]
        if not results:  # the task row can appear a moment after the upload returns
            return None
        task = results[0]
        status = str(task["status"]).lower()
        data = task.get("result_data") or {}
        if status in ("failure", "revoked"):
            raise PaperlessTaskFailed(task_id, data.get("duplicate_of"))
        if status != "success":
            return None
        ids = task.get("related_document_ids") or []
        doc_id = data.get("document_id") or (ids[0] if ids else None)
        if doc_id is None:
            raise PaperlessTaskFailed(task_id, data.get("duplicate_of"))
        return int(doc_id)

    async def get_document(self, doc_id: int) -> PaperlessDocument:
        data = (await self._request("GET", f"/api/documents/{doc_id}/")).json()
        return PaperlessDocument(
            id=data["id"],
            content=data.get("content") or "",
            mime_type=data.get("mime_type"),
            page_count=data.get("page_count"),
            custom_fields=data.get("custom_fields") or [],
        )

    async def download(self, doc_id: int) -> DownloadedFile:
        """The file as uploaded, not the archive PDF Paperless derives from it."""
        response = await self._request(
            "GET", f"/api/documents/{doc_id}/download/", params={"original": "true"}
        )
        return DownloadedFile(
            content=response.content,
            content_type=response.headers.get("content-type", "application/octet-stream"),
        )

    async def set_custom_fields(self, doc_id: int, values: dict[int, Any]) -> None:
        """Set values by custom field id, keeping the document's other custom fields."""
        document = await self.get_document(doc_id)
        # A PATCH sends the whole list, so merge to avoid dropping fields the user set.
        merged = {item["field"]: item["value"] for item in document.custom_fields}
        merged.update(values)
        await self._request(
            "PATCH",
            f"/api/documents/{doc_id}/",
            json={"custom_fields": [{"field": k, "value": v} for k, v in merged.items()]},
        )
