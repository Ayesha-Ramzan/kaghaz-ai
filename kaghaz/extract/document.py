"""The one function the API calls after OCR."""

from dataclasses import dataclass

import anthropic

from kaghaz.extract.electricity import extract_electricity
from kaghaz.extract.render import normalize_image, render_pdf
from kaghaz.schemas.electricity import ElectricityBill

SUPPORTED_TYPES = ("application/pdf", "image/jpeg", "image/png")


@dataclass(frozen=True, slots=True)
class DocumentExtraction:
    bill: ElectricityBill
    # Pages after the page cap that were never read. The caller should tell the
    # user: a bill's amounts can sit on a page the model did not see.
    skipped: int = 0


def extract_document(
    content: bytes,
    content_type: str,
    ocr_text: str,
    *,
    client: anthropic.Anthropic | None = None,
    model: str | None = None,
) -> DocumentExtraction:
    """Read an uploaded PDF, JPEG or PNG as an electricity bill.

    Raises ValueError for any other content type, kaghaz.extract.render.RenderError
    for an unreadable file, and kaghaz.llm.LLMError if the LLM step fails.
    """
    # Strip parameters such as "; charset=binary", which proxies sometimes add.
    kind = content_type.split(";")[0].strip().lower()
    if kind == "application/pdf":
        pages = render_pdf(content)
        skipped = pages.skipped
    elif kind in ("image/jpeg", "image/png"):
        pages = [normalize_image(content)]
        skipped = 0
    else:
        raise ValueError(f"unsupported content type; expected one of {', '.join(SUPPORTED_TYPES)}")
    bill = extract_electricity(pages, ocr_text, client=client, model=model)
    return DocumentExtraction(bill=bill, skipped=skipped)
