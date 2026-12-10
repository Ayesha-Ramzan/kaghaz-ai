"""What a check reports.

Findings hold bill values and quotes, so they are data for the app to store and
explain. Nothing in this package logs them.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, SerializerFunctionWrapHandler, model_serializer

Severity = Literal["info", "warning", "problem"]
# "unsure" is never a soft "ok": it means the check could not decide.
Status = Literal["flagged", "ok", "unsure"]
Confidence = Literal["high", "medium", "low"]


class EvidenceItem(BaseModel):
    """One bill field a finding relies on, with where it was read."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    field: str
    value: str  # decimal text, never a float
    page: int
    quote: str
    # Set only when the value was read from another stored bill (history checks).
    document_id: int | None = None

    @model_serializer(mode="wrap")
    def _omit_empty_document_id(self, handler: SerializerFunctionWrapHandler) -> dict:
        # Keeps the JSON of single-bill findings exactly as it was.
        data = handler(self)
        if data.get("document_id") is None:
            data.pop("document_id", None)
        return data


class Evidence(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[EvidenceItem] = []
    # The sum or comparison as text, e.g. "510 = 6816 - 6306".
    arithmetic: str = ""
    # Names of the fields that were missing or unreadable (names only: the
    # model's free-text reasons are untrusted and are not copied).
    missing_fields: list[str] = []
    # Charge lines the bill does not have; they were counted as 0 in the arithmetic.
    not_printed_fields: list[str] = []


class Finding(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    severity: Severity
    status: Status
    confidence: Confidence
    title: str
    evidence: Evidence
