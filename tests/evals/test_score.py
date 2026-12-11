from datetime import date
from decimal import Decimal

import pytest

from evals.labels import FIELD_NAMES, load_labels
from evals.run import main, stub_predictions
from evals.score import compare, score


@pytest.mark.parametrize(
    "name, expected, predicted, outcome",
    [
        ("due_date", "2026-03-24", "24-MAR-26", "correct"),
        ("due_date", "2026-03-04", date(2026, 3, 4), "correct"),
        ("billing_month", "2026-03", "MAR 26", "correct"),
        ("gst", "1234.50", "Rs. 1,234.50", "correct"),
        ("gst", "1234.50", Decimal("1234.5"), "correct"),
        ("fpa", "-120.00", "120.00 CR", "correct"),
        ("fpa", "-120.00", "120.00", "wrong"),
        ("reference_number", "00 00000 0000001", "00-00000-0000001", "correct"),
        ("company", "K-Electric", "k-electric", "correct"),
        ("units", "100", "about 100", "wrong"),
        ("units", "100", None, "missing"),
        ("arrears", None, "50", "spurious"),
        ("arrears", None, None, "correct"),
    ],
)
def test_compare(name, expected, predicted, outcome):
    assert compare(name, expected, predicted) == outcome


def test_strict_scores_and_error_list():
    labels = load_labels()[:2]
    predictions = {
        label.id: {name: label.expected(name) for name in FIELD_NAMES} for label in labels
    }
    predictions[labels[0].id]["issue_date"] = None  # not a key field
    report = score(labels, predictions)
    assert (report.strict_key, report.strict_all) == (2, 1)
    assert report.errors == [(labels[0].id, "issue_date", "missing")]
    assert report.fields["issue_date"].correct == 1


def test_unpredicted_document_scores_nothing():
    report = score(load_labels()[:1], {})
    assert sum(s.correct for s in report.fields.values()) == 0
    assert len(report.errors) == len(FIELD_NAMES)


def test_stub_report(capsys):
    labels = load_labels()
    assert main(["--stub"]) == 0
    out = capsys.readouterr().out
    assert "Dataset: 10 documents (10 synthetic, 0 real)" in out
    assert "Commit: " in out and "NOT an accuracy measurement" in out
    assert score(labels, stub_predictions(labels)).errors
    # The report names fields, never their values.
    assert labels[0].fields.reference_number not in out


def test_live_is_reserved():
    assert main(["--live"]) == 2
