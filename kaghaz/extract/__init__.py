"""The document pipeline."""

from kaghaz.extract.document import (
    DocumentExtraction,
    DocumentType,
    NoFieldsRead,
    extract_document,
)
from kaghaz.extract.electricity import extract_electricity
from kaghaz.extract.gas import extract_gas
from kaghaz.extract.household import extract_bank, extract_rent
from kaghaz.extract.questions import NOT_FOUND, RentAnswer, answer_question
from kaghaz.extract.render import RenderedPages, RenderError

__all__ = [
    "NOT_FOUND",
    "RentAnswer",
    "answer_question",
    "extract_bank",
    "extract_rent",
    "DocumentExtraction",
    "DocumentType",
    "RenderError",
    "RenderedPages",
    "NoFieldsRead",
    "extract_document",
    "extract_electricity",
    "extract_gas",
]
