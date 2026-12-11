import json
import shutil

import pytest

from evals import live
from evals.labels import (
    DATA_DIRS,
    NOT_PRINTED,
    TYPES_BY_DOCUMENT,
    check_dataset,
    load_labels,
)
from evals.redact import CATEGORIES, redact
from evals.run import main
from evals.score import KEY_FIELDS_BY_TYPE, compare, score
from kaghaz.extract import DocumentExtraction, NoFieldsRead
from kaghaz.schemas.electricity import ElectricityBill
from kaghaz.schemas.gas import GasBill
from kaghaz.schemas.household import BankStatement, Debit, RentAgreement

SCHEMAS = {
    "electricity_bill": ElectricityBill,
    "gas_bill": GasBill,
    "rent_agreement": RentAgreement,
    "bank_statement": BankStatement,
}
COUNTS = {"electricity_bill": 10, "gas_bill": 2, "rent_agreement": 1, "bank_statement": 1}
TYPES = list(SCHEMAS)


def read_as(label):
    """What a perfect extraction of this label returns."""
    data = {}
    for name in TYPES_BY_DOCUMENT[label.doc_type]:
        value = label.expected(name)
        if value is NOT_PRINTED:
            data[name] = {"not_printed": True}
        elif value is None:
            data[name] = {"missing_reason": "unreadable"}
        else:
            data[name] = {"value": value, "evidence": {"page": 1, "quote": "SECRETQUOTE"}}
    debits = ()
    if label.doc_type == "bank_statement":
        debits = (
            Debit(
                date="2027-02-04",
                description="SECRETPAYEE",
                amount="25.50",
                evidence={"page": 1, "quote": "SECRETQUOTE"},
            ),
        )
    bill = SCHEMAS[label.doc_type].model_validate(data)
    return DocumentExtraction(bill=bill, debits=debits)


def perfect(doc_type):
    folder = DATA_DIRS[doc_type]
    results = {(folder / x.image).read_bytes(): read_as(x) for x in load_labels(folder)}
    return lambda image, ocr: results[image]


@pytest.mark.parametrize("doc_type", TYPES)
def test_fixtures_are_valid_safe_and_of_one_type(doc_type):
    folder = DATA_DIRS[doc_type]
    labels = load_labels(folder)
    assert check_dataset(folder) == []
    assert [x.doc_type for x in labels] == [doc_type] * COUNTS[doc_type]
    assert all(x.synthetic for x in labels)
    assert set(KEY_FIELDS_BY_TYPE[doc_type]) <= set(TYPES_BY_DOCUMENT[doc_type])


@pytest.mark.parametrize("doc_type", TYPES)
def test_stub_report_per_type(doc_type, capsys):
    assert main(["--stub", "--document-type", doc_type]) == 0
    out = capsys.readouterr().out
    assert f"Dataset: {COUNTS[doc_type]} documents" in out
    assert "NOT an accuracy measurement" in out
    assert "missing" in out  # the stub's deliberate mistake
    # The electricity header is unchanged.
    assert (f"Document type: {doc_type}" in out) == (doc_type != "electricity_bill")


@pytest.mark.parametrize("doc_type", TYPES)
def test_live_report_per_type_scores_and_caches(doc_type, tmp_path, capsys):
    argv = ["--live", "--document-type", doc_type]
    assert main(argv, extractor=perfect(doc_type), cache_dir=tmp_path) == 0
    first = capsys.readouterr().out
    assert main(argv, extractor=perfect(doc_type), cache_dir=tmp_path) == 0
    second = capsys.readouterr().out
    n = COUNTS[doc_type]
    for out in (first, second):
        assert f"Strict documents, all fields: 100.0% ({n}/{n})" in out
        assert "SECRET" not in out
    assert f"LLM calls: 0, cache hits: {n}" in second
    # Bank checks need the debits, which must survive the cache.
    checks = lambda text: text[text.index("Checks,") :]
    assert checks(first) == checks(second)


def test_bank_checks_run_and_false_alarms_are_not_claimed(tmp_path, capsys):
    argv = ["--live", "--document-type", "bank_statement"]
    main(argv, extractor=perfect("bank_statement"), cache_dir=tmp_path)
    out = capsys.readouterr().out
    assert "statement_balance" in out and "statement_fees" in out
    assert "False alarms: not measured" in out


def test_real_extractor_is_given_the_document_type(tmp_path, monkeypatch):
    seen = []
    fake = perfect("gas_bill")

    def extract_document(image, content_type, ocr, **kwargs):
        seen.append(kwargs["document_type"])
        return fake(image, ocr)

    monkeypatch.setattr("evals.run.extract_document", extract_document)
    monkeypatch.setattr("evals.run.api_key", lambda: "test-key")
    assert main(["--live", "--document-type", "gas_bill"], cache_dir=tmp_path) == 0
    assert seen == ["gas_bill", "gas_bill"]


def test_nothing_read_is_recorded_and_the_run_continues(tmp_path, capsys):
    good = perfect("gas_bill")
    first = (DATA_DIRS["gas_bill"] / "synthetic-gas-001.png").read_bytes()

    def extractor(image, ocr):
        if image == first:
            raise NoFieldsRead("SECRETMESSAGE")
        return good(image, ocr)

    argv = ["--live", "--document-type", "gas_bill"]
    assert main(argv, extractor=extractor, cache_dir=tmp_path) == 0
    out = capsys.readouterr().out
    assert "synthetic-gas-001  nothing read" in out
    assert "Strict documents, all fields: 50.0% (1/2)" in out
    for name in TYPES_BY_DOCUMENT["gas_bill"]:
        assert f"synthetic-gas-001  {name}  missing" in out
    assert "SECRET" not in out


def test_other_value_errors_still_stop_the_run(tmp_path):
    def broken(image, ocr):
        raise ValueError("a bug, not an unreadable document")

    with pytest.raises(ValueError):
        main(["--live"], extractor=broken, cache_dir=tmp_path)


@pytest.mark.parametrize(
    "expected, predicted, outcome",
    [
        (NOT_PRINTED, NOT_PRINTED, "correct"),
        (NOT_PRINTED, None, "missing"),  # called unreadable
        (NOT_PRINTED, "40.00", "spurious"),
        (None, NOT_PRINTED, "marked_not_printed"),  # unreadable, claimed absent
        ("40.00", NOT_PRINTED, "marked_not_printed"),
        (None, None, "correct"),
    ],
)
def test_not_printed_is_not_the_same_as_unreadable(expected, predicted, outcome):
    assert compare("meter_rent", expected, predicted) == outcome


@pytest.mark.parametrize(
    "name, expected, predicted, outcome",
    [
        ("opening_balance", "-500.00", "500.00 DR", "correct"),
        ("opening_balance", "500.00", "500.00 CR", "correct"),
        ("total_debits", "225.50", "225.50 DR", "correct"),
        ("closing_balance", "500.00", "500.00 DR", "wrong"),
    ],
)
def test_bank_amounts_use_statement_signs(name, expected, predicted, outcome):
    types = TYPES_BY_DOCUMENT["bank_statement"]
    assert compare(name, expected, predicted, types) == outcome


@pytest.mark.parametrize("doc_type", TYPES)
def test_scoring_per_type_catches_a_wrong_key_field(doc_type):
    label = load_labels(DATA_DIRS[doc_type])[0]
    fields = {name: label.expected(name) for name in TYPES_BY_DOCUMENT[doc_type]}
    assert score([label], {label.id: fields}).strict_all == 1
    key = next(n for n in KEY_FIELDS_BY_TYPE[doc_type] if isinstance(fields[n], str))
    report = score([label], {label.id: fields | {key: None}})
    assert (report.strict_key, report.errors) == (0, [(label.id, key, "missing")])


def test_types_are_never_scored_together():
    mixed = load_labels()[:1] + load_labels(DATA_DIRS["gas_bill"])[:1]
    with pytest.raises(ValueError):
        score(mixed, {})


def edited(tmp_path, kind, **changes):
    source = min(DATA_DIRS[kind].glob("*.json"))
    for path in (source, source.with_suffix(".png")):
        shutil.copy(path, tmp_path)
    label = json.loads(source.read_text())
    label["fields"].update(changes.pop("fields", {}))
    label.update(changes)
    (tmp_path / source.name).write_text(json.dumps(label))
    return tmp_path


@pytest.mark.parametrize(
    "doc_type, changes",
    [
        ("electricity_bill", {"not_printed": ["due_date"], "fields": {"due_date": None}}),
        ("electricity_bill", {"not_printed": ["tv_fee"]}),  # listed but has a value
        ("gas_bill", {"not_printed": ["SECRETNAME"]}),
        ("gas_bill", {"fields": {"units": "5"}}),  # an electricity field
        ("rent_agreement", {"not_printed": ["deposit"], "fields": {"deposit": None}}),
        ("rent_agreement", {"synthetic": False}),  # party names still labelled
        ("bank_statement", {"fields": {"opening_balance": "SECRETVALUE"}}),
        ("bank_statement", {"doc_type": "SECRETTYPE"}),
    ],
)
def test_invalid_labels_are_rejected_without_echoing_input(tmp_path, doc_type, changes):
    folder = edited(tmp_path, doc_type, **changes)
    with pytest.raises(ValueError) as error:
        load_labels(folder)
    assert "SECRET" not in str(error.value)


def test_old_label_without_not_printed_stays_valid(tmp_path):
    folder = edited(tmp_path, "electricity_bill")
    path = folder / "synthetic-001.json"
    label = json.loads(path.read_text())
    del label["not_printed"]
    path.write_text(json.dumps(label))
    (loaded,) = load_labels(folder)
    assert loaded.not_printed == []
    # An unmarked null is unreadable, so the sum cannot be vouched for.
    assert not live.components_add_up(loaded)


@pytest.mark.parametrize("doc_type", ["electricity_bill", "gas_bill"])
def test_synthetic_bill_charges_add_up(doc_type):
    assert all(live.components_add_up(x) for x in load_labels(DATA_DIRS[doc_type]))


@pytest.mark.parametrize("doc_type", TYPES)
def test_redaction_writes_into_each_dataset_folder(doc_type, tmp_path):
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    source = min(DATA_DIRS[doc_type].glob("*.png"))
    manifest = tmp_path / "boxes.json"
    box = {"x": 1, "y": 1, "w": 5, "h": 5, "category": "name"}
    manifest.write_text(
        json.dumps({"boxes": [box], "not_present": [c for c in CATEGORIES if c != "name"]})
    )
    out = tmp_path / "repo" / "evals" / DATA_DIRS[doc_type].name / "x-001.png"
    redact(source, manifest, out)
    assert out.exists()
