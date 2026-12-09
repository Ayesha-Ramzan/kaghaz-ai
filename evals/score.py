"""Compare predictions with ground truth, field by field."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from evals.labels import FIELD_NAMES, FIELD_TYPES, PARSERS, Label

# "Bill fields that matter" in .claude/rules/hard-won-documents.md.
KEY_FIELDS = (
    "reference_number",
    "consumer_number",
    "billing_month",
    "due_date",
    "units",
    "fpa",
    "gst",
    "electricity_duty",
    "tv_fee",
    "meter_rent",
    "arrears",
    "amount_within_due_date",
    "amount_after_due_date",
)


def normalize(name: str, value: object) -> object:
    """A comparable form of a value; None stays None.

    A value its type cannot parse stays a plain string, so it never matches.
    """
    if value is None:
        return None
    kind = FIELD_TYPES[name]
    if kind in PARSERS:
        try:
            return PARSERS[kind](value)
        except ValueError:
            return f"unparseable:{value}"
    if kind == "id":
        return re.sub(r"[\s-]", "", str(value)).casefold()
    return " ".join(str(value).split()).casefold()


def compare(name: str, expected: object, predicted: object) -> str:
    """One of: correct, wrong, missing, spurious."""
    expected, predicted = normalize(name, expected), normalize(name, predicted)
    if expected == predicted:
        return "correct"
    if predicted is None:
        return "missing"
    return "spurious" if expected is None else "wrong"


@dataclass(frozen=True)
class FieldScore:
    total: int
    printed: int  # documents where the truth has a value
    correct: int


@dataclass(frozen=True)
class Report:
    documents: int
    fields: dict[str, FieldScore]
    strict_key: int
    strict_all: int
    errors: list[tuple[str, str, str]]  # (document id, field, kind)


def score(labels: Sequence[Label], predictions: Mapping[str, Mapping[str, object]]) -> Report:
    """A document or field without a prediction counts as not extracted."""
    totals = dict.fromkeys(FIELD_NAMES, 0)
    printed = dict.fromkeys(FIELD_NAMES, 0)
    errors: list[tuple[str, str, str]] = []
    strict_key = strict_all = 0
    for label in labels:
        predicted = predictions.get(label.id)
        wrong: set[str] = set()
        for name in FIELD_NAMES:
            expected = getattr(label.fields, name)
            printed[name] += expected is not None
            # A document that failed entirely must not win points for its nulls.
            if predicted is None:
                outcome = "missing"
            else:
                outcome = compare(name, expected, predicted.get(name))
            if outcome == "correct":
                totals[name] += 1
            else:
                wrong.add(name)
                errors.append((label.id, name, outcome))
        strict_all += not wrong
        strict_key += not wrong & set(KEY_FIELDS)
    return Report(
        documents=len(labels),
        fields={n: FieldScore(len(labels), printed[n], totals[n]) for n in FIELD_NAMES},
        strict_key=strict_key,
        strict_all=strict_all,
        errors=errors,
    )
