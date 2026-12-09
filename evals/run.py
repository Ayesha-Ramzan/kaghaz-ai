"""Score a predictor against the dataset and print the report.

    python -m evals.run --stub

Reports hold document ids, field names and error kinds, never values.
"""

import argparse
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from evals.labels import DATA_DIR, FIELD_NAMES, FIELD_TYPES, Label, load_labels
from evals.score import Report, score

ROOT = Path(__file__).resolve().parents[1]


def stub_predictions(labels: Sequence[Label]) -> dict[str, dict]:
    """The truth with one deliberate mistake per odd document.

    It exercises the harness; echoing the truth would print a 100% that could be
    mistaken for a result.
    """
    predictions = {}
    for index, label in enumerate(labels):
        fields = label.fields.model_dump()
        if index % 2:
            fields[("due_date", "units", "gst", "arrears")[index // 2 % 4]] = None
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


def format_report(report: Report, *, predictor: str, commit: str, synthetic: int) -> str:
    n = report.documents
    correct = sum(s.correct for s in report.fields.values())
    lines = [
        f"Predictor: {predictor}",
        f"Commit: {commit}",
        f"Dataset: {n} documents ({synthetic} synthetic, {n - synthetic} real)",
        "",
        f"{'field':<26}{'type':<10}{'printed':>8}{'correct':>18}",
    ]
    for name in FIELD_NAMES:
        s = report.fields[name]
        lines.append(
            f"{name:<26}{FIELD_TYPES[name]:<10}{s.printed:>8}{_percent(s.correct, s.total):>18}"
        )
    lines += [
        "",
        f"All fields: {_percent(correct, n * len(FIELD_NAMES))}",
        f"Strict documents, key fields: {_percent(report.strict_key, n)}",
        f"Strict documents, all fields: {_percent(report.strict_all, n)}",
        "",
        f"Wrong fields ({len(report.errors)}):",
    ]
    lines += [f"  {doc}  {name}  {kind}" for doc, name, kind in report.errors] or ["  none"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--stub", action="store_true", help="score the built-in stub")
    mode.add_argument("--live", action="store_true", help="reserved")
    parser.add_argument("--data", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)

    if args.live:
        print("--live is not implemented yet", file=sys.stderr)
        return 2
    labels = load_labels(args.data)
    if not labels:
        print("no labels found", file=sys.stderr)
        return 1
    print(
        format_report(
            score(labels, stub_predictions(labels)),
            predictor="stub (harness check, NOT an accuracy measurement)",
            commit=commit_id(),
            synthetic=sum(label.synthetic for label in labels),
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
