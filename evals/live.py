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
from decimal import Decimal
from pathlib import Path

from evals.labels import FIELD_NAMES, FIELD_TYPES, Label
from kaghaz.checks import MONEY_TOLERANCE, Finding, run_checks
from kaghaz.config import get_settings
from kaghaz.extract import DocumentExtraction, RenderError
from kaghaz.extract.electricity import PROMPT
from kaghaz.llm import DEFAULT_MODEL, LLMError
from kaghaz.schemas.electricity import ElectricityBill

EVALS_DIR = Path(__file__).parent
CACHE_DIR = EVALS_DIR / ".cache"
RAW_DIR = EVALS_DIR / "raw"

# (png bytes, ocr text) -> result; the real one is kaghaz.extract.extract_document.
Extractor = Callable[[bytes, str], DocumentExtraction]

_COMPONENTS = (
    ["energy_charges", "fpa", "gst", "electricity_duty", "tv_fee", "meter_rent", "arrears"]
)


def resolve_model(override: str | None = None) -> str:
    # Same order as kaghaz.llm, so the report names the model that really ran.
    return override or os.environ.get("KAGHAZ_MODEL") or DEFAULT_MODEL


def api_key() -> str | None:
    """The configured key, or None. Never printed."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        try:
            key = get_settings().anthropic_api_key.get_secret_value()
        except Exception:  # noqa: BLE001 - a broken .env must not leak its contents
            return None
    return key or None


def read_ocr(label: Label, dirs: Sequence[Path]) -> str:
    """OCR text from `<id>.ocr.txt`; none is committed, real ones stay in evals/raw/."""
    for folder in dirs:
        path = folder / f"{label.id}.ocr.txt"
        if path.is_file():
            return path.read_text(encoding="utf-8")
    return ""


def cache_path(cache_dir: Path, image: bytes, ocr: str, model: str) -> Path:
    # The prompt and OCR text are part of the key: changing either must not
    # return an answer to a different question.
    variant = hashlib.sha256(f"{PROMPT}\0{ocr}".encode()).hexdigest()[:12]
    safe_model = re.sub(r"[^A-Za-z0-9._-]", "_", model)
    return cache_dir / f"{hashlib.sha256(image).hexdigest()}-{safe_model}-{variant}.json"


def _encode(result: DocumentExtraction) -> str:
    def default(value: object) -> str:
        if isinstance(value, (Decimal, date)):
            return value.isoformat() if isinstance(value, date) else str(value)
        raise TypeError("not serializable")

    data = {"skipped": result.skipped, "bill": result.bill.model_dump(mode="python")}
    return json.dumps(data, default=default)


def _decode(text: str) -> DocumentExtraction:
    data = json.loads(text)
    bill = data["bill"]
    for name in FIELD_NAMES:
        value, kind = bill[name]["value"], FIELD_TYPES[name]
        if value is None:
            continue
        if kind in ("date", "month"):
            bill[name]["value"] = date.fromisoformat(value)
        elif kind in ("money", "quantity"):
            bill[name]["value"] = Decimal(value)
    return DocumentExtraction(bill=ElectricityBill.model_validate(bill), skipped=int(data["skipped"]))


def _load(path: Path) -> DocumentExtraction | None:
    try:
        return _decode(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError):
        # Missing, corrupt or from an older schema: ask again. Errors are not
        # shown, since they could quote the file.
        return None


def _store(path: Path, result: DocumentExtraction) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(_encode(result), encoding="utf-8")
    temp.replace(path)  # a crash must not leave half a file that reads as a hit


def uncached(
    labels: Sequence[Label], data_dir: Path, ocr_dirs: Sequence[Path], model: str, cache_dir: Path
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
            )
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
    labels: Sequence[Label],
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
        path = cache_path(cache_dir, image, ocr, model)
        extraction = None if refresh else _load(path)
        if extraction is not None:
            result.cache_hits += 1
        else:
            result.calls += 1
            try:
                extraction = extractor(image, ocr)
            except (LLMError, RenderError) as error:
                # Class name only: messages are not guaranteed free of content.
                # A failure is not cached, so a rerun tries again.
                result.failed[label.id] = type(error).__name__
                continue
            _store(path, extraction)
        bill = extraction.bill
        result.predictions[label.id] = {n: getattr(bill, n).value for n in FIELD_NAMES}
        result.findings[label.id] = run_checks(bill)
    return result


def components_add_up(label: Label) -> bool:
    """True if the labelled charges sum to the labelled amount within the tolerance.

    Charges labelled null are taken as not printed (zero), as on the synthetic bills.
    """
    fields = label.fields
    if fields.amount_within_due_date is None:
        return False
    total = sum(
        (Decimal(getattr(fields, name)) for name in _COMPONENTS if getattr(fields, name)),
        Decimal(0),
    )
    return abs(total - Decimal(fields.amount_within_due_date)) <= MONEY_TOLERANCE


def summarize_checks(
    labels: Sequence[Label], findings: dict[str, list[Finding]]
) -> tuple[dict[str, dict[str, int]], list[tuple[str, str]]]:
    """Counts per check code and status, and false alarms as (document id, code)."""
    counts: dict[str, dict[str, int]] = {}
    alarms: list[tuple[str, str]] = []
    for label in labels:
        consistent = components_add_up(label)
        for finding in findings.get(label.id, []):
            row = counts.setdefault(finding.code, {"ok": 0, "flagged": 0, "unsure": 0})
            row[finding.status] += 1
            if finding.status == "flagged" and consistent:
                alarms.append((label.id, finding.code))
    return counts, alarms
