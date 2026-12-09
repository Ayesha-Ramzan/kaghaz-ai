"""Compare predictions with ground truth, field by field."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from evals.labels import FIELD_TYPES, PARSERS, TYPES_BY_DOCUMENT, DatasetLabel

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
GAS_KEY_FIELDS = ("consumer_number", "billing_month", "due_date", "energy_mmbtu",
                  "gas_charges", "amount_within_due_date", "amount_after_due_date")
KEY_FIELDS_BY_TYPE = {
    "electricity_bill": KEY_FIELDS,
    "gas_bill": GAS_KEY_FIELDS,
    "rent_agreement": ("rent_amount", "rent_payment_day", "start_date", "end_date", "deposit", "notice_clause"),
    "bank_statement": ("start_date", "end_date", "opening_balance", "closing_balance", "total_debits", "total_credits"),
}


def normalize(name: str, value: object, *, field_types: dict[str, str] = FIELD_TYPES) -> object:
    """A comparable form of a value; None stays None.

    A value its type cannot parse stays a plain string, so it never matches.
    """
    if value is None:
        return None
    kind = field_types[name]
    if kind in PARSERS:
        try:
            return PARSERS[kind](value)
        except ValueError:
            return f"unparseable:{value}"
    if kind == "id":
        return re.sub(r"[\s-]", "", str(value)).casefold()
    return " ".join(str(value).split()).casefold()


def compare(name: str, expected: object, predicted: object, *, field_types: dict[str, str] = FIELD_TYPES) -> str:
    """One of: correct, wrong, missing, spurious."""
    expected = normalize(name, expected, field_types=field_types)
    predicted = normalize(name, predicted, field_types=field_types)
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


def score(labels: Sequence[DatasetLabel], predictions: Mapping[str, Mapping[str, object]]) -> Report:
    """A document or field without a prediction counts as not extracted."""
    doc_type = labels[0].doc_type if labels else "electricity_bill"
    if any(label.doc_type != doc_type for label in labels):
        raise ValueError("score one document type at a time")
    field_types = TYPES_BY_DOCUMENT[doc_type]
    key_fields = set(KEY_FIELDS_BY_TYPE[doc_type])
    totals = dict.fromkeys(field_types, 0)
    printed = dict.fromkeys(field_types, 0)
    errors: list[tuple[str, str, str]] = []
    strict_key = strict_all = 0
    for label in labels:
        predicted = predictions.get(label.id)
        wrong: set[str] = set()
        for name in field_types:
            expected = getattr(label.fields, name)
            printed[name] += expected is not None
            # A document that failed entirely must not win points for its nulls.
            if predicted is None:
                outcome = "missing"
            else:
                outcome = compare(name, expected, predicted.get(name), field_types=field_types)
            if outcome == "correct":
                totals[name] += 1
            else:
                wrong.add(name)
                errors.append((label.id, name, outcome))
        strict_all += not wrong
        strict_key += not wrong & key_fields
    return Report(
        documents=len(labels),
        fields={n: FieldScore(len(labels), printed[n], totals[n]) for n in field_types},
        strict_key=strict_key,
        strict_all=strict_all,
        errors=errors,
    )
