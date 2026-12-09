"""Score a predictor against the dataset and print the report.

    python -m evals.run --stub          # harness check, no key needed
    python -m evals.run --live          # real extraction; results cached in evals/.cache/

Reports hold document ids, field names, check codes and counts, never values.
"""

import argparse
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import anthropic

from evals.labels import (
    DATA_BY_DOCUMENT,
    TYPES_BY_DOCUMENT,
    DatasetLabel,
    check_dataset,
    load_labels,
)
from evals.live import (
    CACHE_DIR,
    RAW_DIR,
    Extractor,
    LiveResult,
    api_key,
    resolve_model,
    run_live,
    summarize_checks,
    uncached,
)
from evals.score import Report, score
from kaghaz.extract import extract_document

ROOT = Path(__file__).resolve().parents[1]
STUB_ERRORS = {
    "electricity_bill": ("due_date", "units", "gst", "arrears"),
    "gas_bill": ("due_date", "energy_mmbtu", "gst", "arrears"),
    "rent_agreement": ("end_date", "rent_amount", "notice_clause", "deposit"),
    "bank_statement": ("closing_balance", "opening_balance", "total_debits", "total_fees"),
}


def stub_predictions(labels: Sequence[DatasetLabel]) -> dict[str, dict]:
    """The truth with one deliberate mistake per odd document.

    It exercises the harness; echoing the truth would print a 100% that could be
    mistaken for a result.
    """
    predictions = {}
    for index, label in enumerate(labels):
        fields = label.fields.model_dump()
        if index % 2:
            fields[STUB_ERRORS[label.doc_type][index // 2 % 4]] = None
        predictions[label.id] = fields
    return predictions


def commit_id() -> str:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True
        ).stdout.strip()

    try:
        head = git("rev-parse", "--short", "HEAD")
        dirty = git("status", "--porcelain", "--", "kaghaz", "evals")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{head} (uncommitted changes)" if dirty else head


def _percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.1f}% ({part}/{whole})"


def format_report(
    report: Report, *, predictor: str, commit: str, synthetic: int,
    doc_type: str = "electricity_bill",
) -> str:
    n = report.documents
    correct = sum(s.correct for s in report.fields.values())
    lines = [
        f"Predictor: {predictor}",
        f"Document type: {doc_type}",
        f"Commit: {commit}",
        f"Dataset: {n} documents ({synthetic} synthetic, {n - synthetic} real)",
        "",
        f"{'field':<26}{'type':<10}{'printed':>8}{'correct':>18}",
    ]
    field_types = TYPES_BY_DOCUMENT[doc_type]
    for name in field_types:
        s = report.fields[name]
        lines.append(
            f"{name:<26}{field_types[name]:<10}{s.printed:>8}{_percent(s.correct, s.total):>18}"
        )
    lines += [
        "",
        f"All fields: {_percent(correct, n * len(field_types))}",
        f"Strict documents, key fields: {_percent(report.strict_key, n)}",
        f"Strict documents, all fields: {_percent(report.strict_all, n)}",
        "",
        f"Wrong fields ({len(report.errors)}):",
    ]
    lines += [f"  {doc}  {name}  {kind}" for doc, name, kind in report.errors] or ["  none"]
    return "\n".join(lines)


def format_live_section(labels: Sequence[DatasetLabel], live: LiveResult) -> str:
    """Checks and failures: ids, codes and counts only."""
    counts, alarms = summarize_checks(labels, live.findings)
    lines = [
        "",
        f"LLM calls: {live.calls}, cache hits: {live.cache_hits}",
        f"Failed documents, scored as not extracted ({len(live.failed)}):",
    ]
    lines += [f"  {doc}  {kind}" for doc, kind in live.failed.items()] or ["  none"]
    lines += ["", f"Checks, documents per status ({len(live.findings)} documents checked):"]
    lines.append(f"  {'code':<20}{'ok':>6}{'flagged':>9}{'unsure':>8}")
    lines += [
        f"  {code:<20}{row['ok']:>6}{row['flagged']:>9}{row['unsure']:>8}"
        for code, row in sorted(counts.items())
    ] or ["  none"]
    lines += ["", f"Charge-total false alarms ({len(alarms)}):"]
    lines += [f"  {doc}  {code}" for doc, code in alarms] or ["  none"]
    return "\n".join(lines)


def _default_extractor(key: str, model: str, doc_type: str) -> Extractor:
    client = anthropic.Anthropic(api_key=key)
    return lambda image, ocr: extract_document(
        image, "image/png", ocr, client=client, model=model, document_type=doc_type
    )


def _labels_for(args: argparse.Namespace) -> list[DatasetLabel]:
    return [label for label in load_labels(args.data) if label.doc_type == args.document_type]


def run_live_report(args: argparse.Namespace, extractor: Extractor | None, cache_dir: Path) -> int:
    labels = _labels_for(args)
    if not labels:
        print("no labels found", file=sys.stderr)
        return 1
    # Images go to the LLM provider: refuse any that is not synthetic or redacted.
    if problems := check_dataset(args.data):
        print("refused: the dataset is not safe to send:", *problems, sep="\n  ", file=sys.stderr)
        return 1
    model = resolve_model(args.model)
    ocr_dirs = (args.data, RAW_DIR)
    if extractor is None:
        pending = labels if args.refresh else uncached(labels, args.data, ocr_dirs, model, cache_dir)
        key = api_key()
        if pending and not key:
            print(
                f"--live needs {len(pending)} LLM call(s) but no API key is configured: "
                "set ANTHROPIC_API_KEY (or anthropic_api_key in .env).",
                file=sys.stderr,
            )
            return 2
        extractor = _default_extractor(key or "", model, args.document_type)
    live = run_live(
        labels,
        args.data,
        extractor=extractor,
        model=model,
        cache_dir=cache_dir,
        ocr_dirs=ocr_dirs,
        refresh=args.refresh,
    )
    report = score(labels, live.predictions)
    synthetic = sum(label.synthetic for label in labels)
    text = format_report(
        report, predictor=f"live, model {model}", commit=commit_id(), synthetic=synthetic,
        doc_type=args.document_type,
    )
    print(text + "\n" + format_live_section(labels, live))
    return 0


def main(
    argv: list[str] | None = None,
    *,
    extractor: Extractor | None = None,
    cache_dir: Path = CACHE_DIR,
) -> int:
    """`extractor` and `cache_dir` are for tests, which must not use the network."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--stub", action="store_true", help="score the built-in stub")
    mode.add_argument("--live", action="store_true", help="run the real extraction (needs a key)")
    parser.add_argument("--refresh", action="store_true", help="ignore cached LLM results")
    parser.add_argument("--model", help="model id (default: KAGHAZ_MODEL, then the project default)")
    parser.add_argument("--document-type", choices=TYPES_BY_DOCUMENT, default="electricity_bill")
    parser.add_argument("--data", type=Path)
    args = parser.parse_args(argv)
    if args.data is None:
        args.data = DATA_BY_DOCUMENT[args.document_type]

    if args.live:
        return run_live_report(args, extractor, cache_dir)
    if args.refresh or args.model:
        parser.error("--refresh and --model only apply to --live")
    labels = _labels_for(args)
    if not labels:
        print("no labels found", file=sys.stderr)
        return 1
    print(
        format_report(
            score(labels, stub_predictions(labels)),
            predictor="stub (harness check, NOT an accuracy measurement)",
            commit=commit_id(),
            doc_type=args.document_type,
            synthetic=sum(label.synthetic for label in labels),
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
