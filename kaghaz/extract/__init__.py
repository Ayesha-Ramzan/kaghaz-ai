"""The document pipeline."""

from kaghaz.extract.document import (
    DocumentExtraction,
    DocumentType,
    NoFieldsRead,
    extract_document,
)
from kaghaz.extract.electricity import extract_electricity
from kaghaz.extract.gas import extract_gas
from kaghaz.extract.render import RenderedPages, RenderError

__all__ = [
    "DocumentExtraction",
    "DocumentType",
    "RenderError",
    "RenderedPages",
    "NoFieldsRead",
    "extract_document",
    "extract_electricity",
    "extract_gas",
]
