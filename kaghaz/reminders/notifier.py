"""Where reminders are delivered: a small interface and the Discord webhook.

The webhook URL ends in a secret token, so nothing here puts the URL in an
exception message, and the httpx request log (which prints full URLs at INFO) is
redacted. Errors carry only a status code or a fixed phrase.
"""

import logging
import math
import threading
from typing import Protocol
from urllib.parse import urlsplit

import httpx

# Discord rejects longer messages.
MAX_CONTENT = 2000
# A runaway retry_after must not park a reminder past its due date.
MAX_RETRY_AFTER = 3600.0


class NotifierError(Exception):
    """Base class: the message was not delivered."""


class NotifierUnavailable(NotifierError):
    """The service could not be reached (or the configured URL is unusable)."""


class NotifierRejected(NotifierError):
    def __init__(self, status_code: int):
        super().__init__(f"Notifier returned HTTP {status_code}")
        self.status_code = status_code


class NotifierRateLimited(NotifierRejected):
    def __init__(self, retry_after: float | None):
        super().__init__(429)
        self.retry_after = retry_after


class Notifier(Protocol):
    """Anything that can deliver a reminder. Email or WhatsApp would implement this."""

    async def send(self, text: str) -> None:
        """Deliver `text` or raise NotifierError."""


class _RedactFilter(logging.Filter):
    """Replaces registered secrets in log records before any handler sees them."""

    def __init__(self) -> None:
        super().__init__()
        self._secrets: set[str] = set()
        self._lock = threading.Lock()

    def add(self, *secrets: str) -> None:
        with self._lock:
            self._secrets.update(s for s in secrets if s)

    def filter(self, record: logging.LogRecord) -> bool:
        with self._lock:
            secrets = sorted(self._secrets, key=len, reverse=True)  # URL before its parts
        if secrets:
            message = record.getMessage()
            if any(secret in message for secret in secrets):
                for secret in secrets:
                    message = message.replace(secret, "***")
                record.msg, record.args = message, None
        return True


_redactor = _RedactFilter()
# httpx logs "HTTP Request: POST <full url>" at INFO.
logging.getLogger("httpx").addFilter(_redactor)


def _secret_parts(url: str) -> list[str]:
    try:
        path = urlsplit(url).path
    except ValueError:
        return [url]
    # Long path segments: the webhook id and token. Short ones ("api") are harmless.
    return [url, path, *(part for part in path.split("/") if len(part) >= 6)]


def _retry_after(response: httpx.Response) -> float | None:
    try:
        value = float(response.json()["retry_after"])
    except (ValueError, KeyError, TypeError):
        try:
            value = float(response.headers["retry-after"])
        except (KeyError, ValueError):
            return None
    return min(max(value, 0.0), MAX_RETRY_AFTER) if math.isfinite(value) else None


class DiscordNotifier:
    def __init__(self, webhook_url: str, *, timeout: float = 15):
        self._url = webhook_url
        _redactor.add(*_secret_parts(webhook_url))
        self._http = httpx.AsyncClient(timeout=timeout)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def send(self, text: str) -> None:
        # allowed_mentions: a bill's text is untrusted and must not ping @everyone.
        payload = {"content": text[:MAX_CONTENT], "allowed_mentions": {"parse": []}}
        try:
            response = await self._http.post(self._url, json=payload)
        except (httpx.TransportError, httpx.InvalidURL):
            # Not chained: the cause's message can contain the webhook URL.
            raise NotifierUnavailable("Notifier is unreachable") from None
        if response.status_code == 429:
            raise NotifierRateLimited(_retry_after(response))
        if not response.is_success:
            raise NotifierRejected(response.status_code)
