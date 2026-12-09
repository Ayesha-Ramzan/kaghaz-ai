"""The one function the API calls after OCR."""

from dataclasses import dataclass
from typing import Literal

import anthropic

from kaghaz.extract.electricity import extract_electricity
from kaghaz.extract.gas import extract_gas
from kaghaz.extract.household import Debit, extract_bank, extract_rent
from kaghaz.extract.render import normalize_image, render_pdf
from kaghaz.schemas.electricity import ElectricityBill
from kaghaz.schemas.gas import GasBill
from kaghaz.schemas.household import BankStatement, RentAgreement

SUPPORTED_TYPES = ("application/pdf", "image/jpeg", "image/png")
DocumentType = Literal["electricity_bill", "gas_bill", "rent_agreement", "bank_statement"]


@dataclass(frozen=True, slots=True)
class DocumentExtraction:
    bill: ElectricityBill | GasBill | RentAgreement | BankStatement
    # Pages after the page cap that were never read. The caller should tell the
    # user: a bill's amounts can sit on a page the model did not see.
    skipped: int = 0
    debits: tuple[Debit, ...] = ()


def extract_document(
    content: bytes,
    content_type: str,
    ocr_text: str,
    *,
    client: anthropic.Anthropic | None = None,
    model: str | None = None,
    document_type: DocumentType = "electricity_bill",
) -> DocumentExtraction:
    """Read an uploaded PDF, JPEG or PNG using the selected schema.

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
    debits = ()
    if document_type == "bank_statement":
        result = extract_bank(pages, ocr_text, client=client, model=model)
        bill, debits = result.statement, result.debits
    else:
        extract = {
            "electricity_bill": extract_electricity, "gas_bill": extract_gas, "rent_agreement": extract_rent,
        }[document_type]
        bill = extract(pages, ocr_text, client=client, model=model)
    if all(getattr(bill, name).value is None for name in type(bill).model_fields):
        raise ValueError(f"no {document_type.replace('_', ' ')} fields could be read")
    return DocumentExtraction(bill=bill, skipped=skipped, debits=debits)
