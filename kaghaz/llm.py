"""The only place in Kaghaz that calls an LLM.

Documents carry CNIC numbers, names, addresses and account numbers, so nothing
here logs them, and no exception message or cause holds request or response text.
"""

import base64
import logging
import os
from collections.abc import Sequence
from typing import TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

DEFAULT_MODEL = "claude-sonnet-5-5"
_MAX_TOKENS = 16000
# Without an explicit timeout the SDK raises ValueError, before sending, for a
# non-streaming request as large as our doubled retry.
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


def _drop_debug(record: logging.LogRecord) -> bool:
    return record.levelno > logging.DEBUG


# The SDK logs whole request bodies (page images, OCR text) at DEBUG, which
# ANTHROPIC_LOG=debug or a DEBUG root logger would otherwise write out.
logging.getLogger("anthropic._base_client").addFilter(_drop_debug)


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
        blocks.append({"type": "text", "text": f"Page {number}:"})
        blocks.append(
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": _media_type(image),
                    "data": base64.standard_b64encode(image).decode("ascii"),
                },
            }
        )
    if text.strip():
        blocks.append({"type": "text", "text": f"<ocr_text>\n{text}\n</ocr_text>"})
    blocks.append({"type": "text", "text": prompt})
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
    client: anthropic.Anthropic | None = None,
    model: str | None = None,
) -> ModelT:
    """Return a validated `schema` instance read from page images and OCR text.

    Invalid or truncated output is retried once, then raises LLMOutputError.
    """
    content = _content(images, text, prompt)
    model = model or os.environ.get("KAGHAZ_MODEL") or DEFAULT_MODEL
    output_config = {
        "format": {"type": "json_schema", "schema": anthropic.transform_schema(schema)}
    }
    max_tokens = _MAX_TOKENS
    problem = ""

    for attempt in (1, 2):
        try:
            client = client or anthropic.Anthropic()
            response = client.messages.create(
                model=model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": content}],
                output_config=output_config,
                timeout=_TIMEOUT_SECONDS,
            )
        except anthropic.APIStatusError as error:
            # `from None`: API error bodies can echo parts of the request.
            raise LLMRequestError(f"LLM API returned status {error.status_code}") from None
        # TypeError: what the SDK raises when no credentials are configured.
        except (anthropic.AnthropicError, TypeError) as error:
            raise LLMRequestError(f"LLM request failed: {type(error).__name__}") from None

        if response.stop_reason == "refusal":
            raise LLMRefusalError("the model declined to read this document")

        if response.stop_reason == "max_tokens":
            problem = "output was cut off at max_tokens"
            max_tokens *= 2
        else:
            output = "".join(block.text for block in response.content if block.type == "text")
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
                    "type": "text",
                    "text": f"A previous attempt was invalid ({problem}). "
                    "Return only JSON that matches the schema.",
                }
            ]

    raise LLMOutputError(f"invalid output for {schema.__name__} after one retry: {problem}")
