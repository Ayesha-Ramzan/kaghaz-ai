"""Run the real extraction pipeline over the dataset, with an on-disk cache.

The cache holds what the model read, including quotes from the bills, so it lives
in a gitignored folder and is never printed or committed.
"""

import hashlib
import json
import os
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import NamedTemporaryFile

from evals.labels import TYPES_BY_DOCUMENT, DatasetLabel
from kaghaz.checks import MONEY_TOLERANCE, Finding, run_checks
from kaghaz.checks.bank import bank_findings
from kaghaz.checks.gas import check_printed_surcharge
from kaghaz.config import get_settings
from kaghaz.extract import DocumentExtraction, RenderError
from kaghaz.extract.electricity import PROMPT
from kaghaz.extract.gas import PROMPT as GAS_PROMPT
from kaghaz.extract.household import BANK_PROMPT, RENT_PROMPT, Debit
from kaghaz.llm import DEFAULT_MODEL, LLMError
from kaghaz.schemas.electricity import ElectricityBill
from kaghaz.schemas.gas import GasBill
from kaghaz.schemas.household import BankStatement, RentAgreement

EVALS_DIR = Path(__file__).parent
CACHE_DIR = EVALS_DIR / ".cache"
RAW_DIR = EVALS_DIR / "raw"
DOCUMENT_FORMATS = {
    "electricity_bill": (ElectricityBill, PROMPT),
    "gas_bill": (GasBill, GAS_PROMPT),
    "rent_agreement": (RentAgreement, RENT_PROMPT),
    "bank_statement": (BankStatement, BANK_PROMPT),
}

# (png bytes, ocr text) -> result; the real one is kaghaz.extract.extract_document.
Extractor = Callable[[bytes, str], DocumentExtraction]

_COMPONENTS = (
    ["energy_charges", "fpa", "gst", "electricity_duty", "tv_fee", "meter_rent", "arrears"]
)


def resolve_model(override: str | None = None) -> str:
    return override or get_settings().kaghaz_model or DEFAULT_MODEL


def api_key() -> str | None:
    """The configured key, or None. Never printed."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        try:
            key = get_settings().anthropic_api_key.get_secret_value()
        except Exception:  # noqa: BLE001 - a broken .env must not leak its contents
            return None
    return key or None


def read_ocr(label: DatasetLabel, dirs: Sequence[Path]) -> str:
    """Synthetic bills may use a sidecar. Real bills use the redacted image alone."""
    if not label.synthetic:
        return ""
    for folder in dirs:
        path = folder / f"{label.id}.ocr.txt"
        if path.is_file():
            return path.read_text(encoding="utf-8")
    return ""


def cache_path(cache_dir: Path, image: bytes, ocr: str, model: str, doc_type: str = "electricity_bill") -> Path:
    # The prompt and OCR text are part of the key: changing either must not
    # return an answer to a different question.
    _, prompt = DOCUMENT_FORMATS[doc_type]
    variant = hashlib.sha256(f"{prompt}\0{ocr}".encode()).hexdigest()[:12]
    safe_model = re.sub(r"[^A-Za-z0-9._-]", "_", model)
    return cache_dir / f"{hashlib.sha256(image).hexdigest()}-{safe_model}-{variant}.json"


def _encode(result: DocumentExtraction) -> str:
    def default(value: object) -> str:
        if isinstance(value, (Decimal, date)):
            return value.isoformat() if isinstance(value, date) else str(value)
        raise TypeError("not serializable")

    data = {
        "skipped": result.skipped,
        "bill": result.bill.model_dump(mode="python"),
        "debits": [debit.model_dump(mode="json") for debit in result.debits],
    }
    return json.dumps(data, default=default)


def _decode(text: str, doc_type: str) -> DocumentExtraction:
    data = json.loads(text)
    bill = data["bill"]
    for name, kind in TYPES_BY_DOCUMENT[doc_type].items():
        value = bill[name]["value"]
        if value is None:
            continue
        if kind in ("date", "month"):
            bill[name]["value"] = date.fromisoformat(value)
        elif kind in ("money", "quantity"):
            bill[name]["value"] = Decimal(value)
    schema, _ = DOCUMENT_FORMATS[doc_type]
    return DocumentExtraction(
        bill=schema.model_validate(bill), skipped=int(data["skipped"]),
        debits=tuple(Debit.model_validate(row) for row in data.get("debits", [])),
    )


def _load(path: Path, doc_type: str = "electricity_bill") -> DocumentExtraction | None:
    try:
        return _decode(path.read_text(encoding="utf-8"), doc_type)
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation):
        # Missing, corrupt or from an older schema: ask again. Errors are not
        # shown, since they could quote the file.
        return None


def _store(path: Path, result: DocumentExtraction) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(_encode(result))
            stream.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def uncached(
    labels: Sequence[DatasetLabel], data_dir: Path, ocr_dirs: Sequence[Path], model: str, cache_dir: Path
) -> list[str]:
    """Ids that would need an LLM call."""
    return [
        label.id
        for label in labels
        if _load(
            cache_path(
                cache_dir,
                (data_dir / label.image).read_bytes(),
                read_ocr(label, ocr_dirs),
                model,
                label.doc_type,
            ),
            label.doc_type,
        )
        is None
    ]


@dataclass
class LiveResult:
    predictions: dict[str, dict] = field(default_factory=dict)
    findings: dict[str, list[Finding]] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)  # id -> error class name only
    cache_hits: int = 0
    calls: int = 0


def run_live(
    labels: Sequence[DatasetLabel],
    data_dir: Path,
    *,
    extractor: Extractor,
    model: str,
    cache_dir: Path = CACHE_DIR,
    ocr_dirs: Sequence[Path] = (),
    refresh: bool = False,
) -> LiveResult:
    result = LiveResult()
    for label in labels:
        image = (data_dir / label.image).read_bytes()
        ocr = read_ocr(label, ocr_dirs)
        path = cache_path(cache_dir, image, ocr, model, label.doc_type)
        extraction = None if refresh else _load(path, label.doc_type)
        if extraction is not None:
            result.cache_hits += 1
        else:
            result.calls += 1
            try:
                extraction = extractor(image, ocr)
            except (LLMError, RenderError, ValueError) as error:
                # Class name only: messages are not guaranteed free of content.
                # A failure is not cached, so a rerun tries again.
                result.failed[label.id] = type(error).__name__
                continue
            _store(path, extraction)
        bill = extraction.bill
        result.predictions[label.id] = {
            name: getattr(bill, name).value for name in TYPES_BY_DOCUMENT[label.doc_type]
        }
        if isinstance(bill, GasBill):
            result.findings[label.id] = [check_printed_surcharge(bill)]
        elif isinstance(bill, ElectricityBill):
            result.findings[label.id] = run_checks(bill)
        elif isinstance(bill, BankStatement):
            result.findings[label.id] = bank_findings(bill, extraction.debits)
    return result


def components_add_up(label: DatasetLabel) -> bool:
    """True if the labelled charges sum to the labelled amount within the tolerance.

    Only synthetic fixtures define null charges as absent. Real labels may be unreadable.
    """
    if label.doc_type != "electricity_bill":
        return False
    fields = label.fields
    if fields.amount_within_due_date is None:
        return False
    if not label.synthetic and any(getattr(fields, name) is None for name in _COMPONENTS):
        return False
    total = sum(
        (Decimal(getattr(fields, name)) for name in _COMPONENTS if getattr(fields, name)),
        Decimal(0),
    )
    return abs(total - Decimal(fields.amount_within_due_date)) <= MONEY_TOLERANCE


def summarize_checks(
    labels: Sequence[DatasetLabel], findings: dict[str, list[Finding]]
) -> tuple[dict[str, dict[str, int]], list[tuple[str, str]]]:
    """Counts per check code and status, and false alarms as (document id, code)."""
    counts: dict[str, dict[str, int]] = {}
    alarms: list[tuple[str, str]] = []
    for label in labels:
        consistent = components_add_up(label)
        for finding in findings.get(label.id, []):
            row = counts.setdefault(finding.code, {"ok": 0, "flagged": 0, "unsure": 0})
            row[finding.status] += 1
            if finding.code == "components_sum" and finding.status == "flagged" and consistent:
                alarms.append((label.id, finding.code))
    return counts, alarms
