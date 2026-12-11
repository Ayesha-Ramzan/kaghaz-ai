"""The one function the API calls after OCR."""

from dataclasses import dataclass
from typing import Literal, get_args

from kaghaz.extract.electricity import extract_electricity
from kaghaz.extract.gas import extract_gas
from kaghaz.extract.household import extract_bank, extract_rent
from kaghaz.extract.render import normalize_image, render_pdf
from kaghaz.llm import GeminiClient
from kaghaz.schemas.electricity import ElectricityBill
from kaghaz.schemas.gas import GasBill
from kaghaz.schemas.household import BankStatement, Debit, RentAgreement

SUPPORTED_TYPES = ("application/pdf", "image/jpeg", "image/png")
DocumentType = Literal["electricity_bill", "gas_bill", "rent_agreement", "bank_statement"]
_EXTRACTORS = {
    "electricity_bill": extract_electricity,
    "gas_bill": extract_gas,
    "rent_agreement": extract_rent,
}


class NoFieldsRead(ValueError):
    """Nothing of the selected document type could be read."""


@dataclass(frozen=True, slots=True)
class DocumentExtraction:
    # The typed document, whichever kind it is (named before there were others).
    bill: ElectricityBill | GasBill | RentAgreement | BankStatement
    # Pages after the page cap that were never read. The caller should tell the
    # user: a bill's amounts can sit on a page the model did not see.
    skipped: int = 0
    # Money-out rows of a bank statement; empty for every other kind.
    debits: tuple[Debit, ...] = ()


def extract_document(
    content: bytes,
    content_type: str,
    ocr_text: str,
    *,
    client: GeminiClient | None = None,
    model: str | None = None,
    document_type: DocumentType = "electricity_bill",
) -> DocumentExtraction:
    """Read an uploaded PDF, JPEG or PNG as the selected kind of document.

    Raises ValueError for any other content or document type, NoFieldsRead
    (a ValueError) when no field of that type could be read,
    kaghaz.extract.render.RenderError for an unreadable file, and
    kaghaz.llm.LLMError if the LLM step fails.
    """
    if document_type not in get_args(DocumentType):
        raise ValueError("unsupported document type")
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
    debits: tuple[Debit, ...] = ()
    if document_type == "bank_statement":
        bill, debits = extract_bank(pages, ocr_text, client=client, model=model)
    else:
        bill = _EXTRACTORS[document_type](pages, ocr_text, client=client, model=model)
    if all(getattr(bill, name).value is None for name in type(bill).model_fields):
        # Fixed text: nothing from the document may reach an exception.
        raise NoFieldsRead("no field of the selected document type could be read")
    return DocumentExtraction(bill=bill, skipped=skipped, debits=debits)
