import json
import shutil

import pytest

from evals.labels import (
    DATA_DIR,
    FIELD_NAMES,
    FIELD_TYPES,
    SCHEMA_PATH,
    check_dataset,
    label_json_schema,
    load_labels,
)


def test_committed_dataset_is_safe_and_valid():
    assert check_dataset() == []
    assert sum(label.synthetic for label in load_labels()) == 10


def test_schema_file_is_current_and_mirrors_the_bill():
    assert SCHEMA_PATH.read_text(encoding="utf-8") == label_json_schema()
    assert set(FIELD_TYPES) == set(FIELD_NAMES)


def test_synthetic_components_add_up():
    parts = (
        ["energy_charges", "fpa", "gst", "electricity_duty", "tv_fee", "meter_rent", "arrears"]
    )
    from decimal import Decimal

    for label in load_labels():
        fields = label.fields.model_dump()
        total = sum(Decimal(fields[p]) for p in parts if fields[p] is not None)
        assert total == Decimal(fields["amount_within_due_date"])


@pytest.fixture
def data(tmp_path):
    for suffix in ("json", "png"):
        shutil.copy(DATA_DIR / f"synthetic-001.{suffix}", tmp_path)
    return tmp_path


def edit(data, **changes):
    path = data / "synthetic-001.json"
    label = json.loads(path.read_text())
    label["fields"].update(changes.pop("fields", {}))
    label.update(changes)
    path.write_text(json.dumps(label))


def test_real_image_needs_a_matching_redaction_record(data):
    edit(data, synthetic=False, fields={"reference_number": None, "consumer_number": None})
    assert "without a redaction record" in check_dataset(data)[0]
    (data / "synthetic-001.redaction.json").write_text(json.dumps({"sha256": "0" * 64}))
    assert "changed after redaction" in check_dataset(data)[0]


def test_stray_file_is_reported_without_its_name(data):
    (data / "someones-name.jpg").write_bytes(b"x")
    (problem,) = check_dataset(data)
    assert "someones-name" not in problem


@pytest.mark.parametrize(
    "changes",
    [
        {"synthetic": False},  # personal numbers still labelled
        {"fields": {"gst": 12.5}},  # float money
        {"fields": {"due_date": "secret-value"}},
        {"fields": {"units": ""}},
    ],
)
def test_invalid_label_is_rejected_without_echoing_values(data, changes):
    edit(data, **changes)
    with pytest.raises(ValueError) as error:
        load_labels(data)
    assert "secret-value" not in str(error.value)
    assert "TEST-" not in str(error.value)
