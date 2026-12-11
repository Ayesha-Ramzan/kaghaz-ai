"""The only place in Kaghaz that calls an LLM.

Documents carry CNIC numbers, names, addresses and account numbers, so nothing
here logs them, and no exception message or cause holds request or response text.
"""

import base64
import os
import re
import time
from collections.abc import Sequence
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from kaghaz.config import DEFAULT_MODEL, get_settings

_MAX_TOKENS = 16000
_TIMEOUT_SECONDS = 900.0

ModelT = TypeVar("ModelT", bound=BaseModel)


class LLMError(Exception):
    """Base class for LLM failures."""


class LLMRequestError(LLMError):
    """The API call itself failed (network, auth, rate limit, bad request)."""


class LLMRefusalError(LLMError):
    """The model declined the request."""


class LLMOutputError(LLMError):
    """The model's output was still invalid after the retry."""


class GeminiClient:
    """Send document content to the Gemini Developer API."""

    def __init__(self, api_key: str, *, transport: httpx.BaseTransport | None = None):
        self._http = httpx.Client(
            headers={"x-goog-api-key": api_key},
            base_url="https://generativelanguage.googleapis.com/v1beta/",
            timeout=httpx.Timeout(_TIMEOUT_SECONDS, connect=10.0),
            transport=transport,
        )

    def close(self) -> None:
        self._http.close()

    def generate(
        self, *, model: str, parts: list[dict], schema: dict, max_tokens: int
    ) -> tuple[str, str]:
        if not re.fullmatch(r"gemini-[a-zA-Z0-9][a-zA-Z0-9._-]*", model):
            raise LLMRequestError("KAGHAZ_MODEL must be a Gemini model ID")
        payload = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "responseMimeType": "application/json",
                "responseJsonSchema": schema,
            },
        }
        try:
            for delay in (1, 2, None):
                response = self._http.post(f"models/{model}:generateContent", json=payload)
                if response.status_code not in {502, 503, 504} or delay is None:
                    response.raise_for_status()
                    break
                time.sleep(delay)
        except httpx.HTTPStatusError as error:
            raise LLMRequestError(f"Gemini API returned status {error.response.status_code}") from None
        except httpx.RequestError as error:
            raise LLMRequestError(f"Gemini request failed: {type(error).__name__}") from None

        try:
            data = response.json()
            if data.get("promptFeedback", {}).get("blockReason"):
                raise LLMRefusalError("Gemini declined to read this document")
            candidate = (data.get("candidates") or [{}])[0]
            reason = candidate.get("finishReason", "")
            if reason == "MAX_TOKENS":
                return "", reason
            if reason and reason != "STOP":
                raise LLMRefusalError("Gemini did not return a completed answer")
            text = "".join(
                part.get("text", "")
                for part in candidate.get("content", {}).get("parts", [])
                if not part.get("thought")
            )
            return text, reason
        except (ValueError, TypeError, AttributeError, IndexError, KeyError):
            raise LLMRequestError("Gemini returned an invalid response") from None


def _media_type(image: bytes) -> str:
    if image.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if image.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if image[:4] == b"RIFF" and image[8:12] == b"WEBP":
        return "image/webp"
    if image.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    raise ValueError("unsupported image type; expected PNG, JPEG, WEBP or GIF")


def _content(images: Sequence[bytes], text: str, prompt: str) -> list[dict]:
    blocks: list[dict] = []
    for number, image in enumerate(images, start=1):
        blocks.append({"text": f"Page {number}:"})
        blocks.append(
            {
                "inlineData": {
                    "mimeType": _media_type(image),
                    "data": base64.standard_b64encode(image).decode("ascii"),
                },
            }
        )
    if text.strip():
        blocks.append({"text": f"<ocr_text>\n{text}\n</ocr_text>"})
    blocks.append({"text": prompt})
    return blocks


def _safe_path(error: dict) -> str:
    loc = error["loc"]
    # An unexpected key is model output and could hold document content.
    if error["type"] == "extra_forbidden":
        loc = loc[:-1]
    return ".".join(map(str, loc)) or "<root>"


def extract_structured(
    images: Sequence[bytes],
    text: str,
    schema: type[ModelT],
    prompt: str,
    *,
    client: GeminiClient | None = None,
    model: str | None = None,
) -> ModelT:
    """Return a validated `schema` instance read from page images and OCR text.

    Invalid or truncated output is retried once, then raises LLMOutputError.
    """
    if client is None:
        key = get_settings().gemini_api_key.get_secret_value()
        if not key:
            raise LLMRequestError("GEMINI_API_KEY is not configured")
        client = GeminiClient(key)
        try:
            return extract_structured(images, text, schema, prompt, client=client, model=model)
        finally:
            client.close()

    content = _content(images, text, prompt)
    model = model or os.environ.get("KAGHAZ_MODEL") or get_settings().kaghaz_model or DEFAULT_MODEL
    json_schema = schema.model_json_schema()
    max_tokens = _MAX_TOKENS
    problem = ""

    for attempt in (1, 2):
        output, reason = client.generate(
            model=model, parts=content, schema=json_schema, max_tokens=max_tokens
        )
        if reason == "MAX_TOKENS":
            problem = "output was cut off at max_tokens"
            max_tokens *= 2
        else:
            try:
                return schema.model_validate_json(output)
            except ValidationError as error:
                # Only error types and schema paths, never the offending values.
                problem = "; ".join(
                    sorted(
                        {
                            f"{_safe_path(e)}: {e['type']}"
                            for e in error.errors(include_input=False, include_url=False)
                        }
                    )
                )

        if attempt == 1:
            content = content + [
                {
                    "text": f"A previous attempt was invalid ({problem}). "
                    "Return only JSON that matches the schema.",
                }
            ]

    raise LLMOutputError(f"invalid output for {schema.__name__} after one retry: {problem}")
