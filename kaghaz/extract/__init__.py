"""The document pipeline."""

from kaghaz.extract.document import extract_document
from kaghaz.extract.electricity import extract_electricity
from kaghaz.extract.render import RenderedPages, RenderError

__all__ = ["RenderError", "RenderedPages", "extract_document", "extract_electricity"]
