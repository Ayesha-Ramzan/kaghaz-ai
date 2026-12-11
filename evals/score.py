"""Compare predictions with ground truth, field by field."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from evals.labels import (
    FIELD_TYPES,
    NOT_PRINTED,
    PARSERS,
    TYPES_BY_DOCUMENT,
    Label,
)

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


KEY_FIELDS_BY_TYPE = {
    "electricity_bill": KEY_FIELDS,
    "gas_bill": (
        "consumer_number",
        "billing_month",
        "due_date",
        "energy_mmbtu",
        "gas_charges",
        "fixed_charges",
        "gst",
        "meter_rent",
        "arrears",
        "late_payment_surcharge",
        "amount_within_due_date",
        "amount_after_due_date",
    ),
    "rent_agreement": (
        "rent_amount",
        "rent_payment_day",
        "start_date",
        "end_date",
        "deposit",
        "increase_clause",
        "notice_clause",
    ),
    "bank_statement": (
        "start_date",
        "end_date",
        "opening_balance",
        "closing_balance",
        "total_debits",
        "total_credits",
        "total_fees",
    ),
}


def normalize(name: str, value: object, field_types: Mapping[str, str] = FIELD_TYPES) -> object:
    """A comparable form of a value; None and NOT_PRINTED stay as they are.

    A value its type cannot parse stays a plain string, so it never matches.
    """
    if value is None or value is NOT_PRINTED:
        return value
    kind = field_types[name]
    if kind in PARSERS:
        try:
            return PARSERS[kind](value)
        except ValueError:
            return f"unparseable:{value}"
    if kind == "id":
        return re.sub(r"[\s-]", "", str(value)).casefold()
    return " ".join(str(value).split()).casefold()


def compare(
    name: str,
    expected: object,
    predicted: object,
    field_types: Mapping[str, str] = FIELD_TYPES,
) -> str:
    """One of: correct, wrong, missing, spurious, marked_not_printed."""
    expected = normalize(name, expected, field_types)
    predicted = normalize(name, predicted, field_types)
    if expected == predicted:
        return "correct"
    # Worth its own name: the checks count a not-printed charge as zero.
    if predicted is NOT_PRINTED:
        return "marked_not_printed"
    if predicted is None:
        return "missing"
    return "spurious" if expected is None or expected is NOT_PRINTED else "wrong"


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
    """Score documents of one type.

    A document or field without a prediction counts as not extracted.
    """
    doc_types = {label.doc_type for label in labels} or {"electricity_bill"}
    if len(doc_types) > 1:
        raise ValueError("score one document type at a time")
    (doc_type,) = doc_types
    field_types = TYPES_BY_DOCUMENT[doc_type]
    totals = dict.fromkeys(field_types, 0)
    printed = dict.fromkeys(field_types, 0)
    errors: list[tuple[str, str, str]] = []
    strict_key = strict_all = 0
    for label in labels:
        predicted = predictions.get(label.id)
        wrong: set[str] = set()
        for name in field_types:
            printed[name] += getattr(label.fields, name) is not None
            # A document that failed entirely must not win points for its nulls.
            if predicted is None:
                outcome = "missing"
            else:
                outcome = compare(name, label.expected(name), predicted.get(name), field_types)
            if outcome == "correct":
                totals[name] += 1
            else:
                wrong.add(name)
                errors.append((label.id, name, outcome))
        strict_all += not wrong
        strict_key += not wrong & set(KEY_FIELDS_BY_TYPE[doc_type])
    return Report(
        documents=len(labels),
        fields={n: FieldScore(len(labels), printed[n], totals[n]) for n in field_types},
        strict_key=strict_key,
        strict_all=strict_all,
        errors=errors,
    )
