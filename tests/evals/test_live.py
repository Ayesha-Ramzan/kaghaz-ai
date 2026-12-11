import shutil

import pytest

from evals import live
from evals.labels import DATA_DIR, FIELD_NAMES, load_labels
from evals.run import main
from kaghaz.extract import DocumentExtraction
from kaghaz.llm import LLMRequestError
from kaghaz.schemas.electricity import ElectricityBill

SECRET_QUOTE = "SECRETQUOTE-98765"
SECRET_OCR = "SECRETOCR-24680"
SECRET_ERROR = "SECRETERROR-13579"


def bill_from(label, **overrides) -> ElectricityBill:
    data = {}
    for name in FIELD_NAMES:
        value = overrides.get(name, getattr(label.fields, name))
        if name in label.not_printed and name not in overrides:
            data[name] = {"not_printed": True}
        elif value is None:
            data[name] = {"missing_reason": "unreadable"}
        else:
            data[name] = {
                "value": value,
                "evidence": {"page": 1, "quote": f"{SECRET_QUOTE} {value}"},
            }
    return ElectricityBill.model_validate(data)


class FakeExtractor:
    """Reads each synthetic bill back from its label, keyed by image bytes."""

    def __init__(self, data_dir, **overrides):
        self.by_image = {
            (data_dir / label.image).read_bytes(): label for label in load_labels(data_dir)
        }
        self.overrides = overrides
        self.calls = []

    def __call__(self, image, ocr):
        self.calls.append(ocr)
        label = self.by_image[image]
        return DocumentExtraction(bill=bill_from(label, **self.overrides.get(label.id, {})))


@pytest.fixture
def data(tmp_path):
    folder = tmp_path / "data"
    folder.mkdir()
    for label in load_labels()[:3]:
        for name in (f"{label.id}.json", label.image):
            shutil.copy(DATA_DIR / name, folder)
    return folder


@pytest.fixture
def cache(tmp_path):
    return tmp_path / "cache"


def run(argv, data, cache, extractor=None):
    return main([*argv, "--data", str(data)], extractor=extractor, cache_dir=cache)


def test_perfect_extraction_scores_perfectly(data, cache, capsys):
    assert run(["--live"], data, cache, FakeExtractor(data)) == 0
    out = capsys.readouterr().out
    assert "Dataset: 3 documents (3 synthetic, 0 real)" in out
    assert "live, model " in out
    assert "Strict documents, key fields: 100.0% (3/3)" in out
    assert "LLM calls: 3, cache hits: 0" in out


def test_wrong_value_is_scored_and_listed(data, cache, capsys):
    fake = FakeExtractor(data, **{"synthetic-002": {"units": "999"}})
    run(["--live"], data, cache, fake)
    out = capsys.readouterr().out
    assert "synthetic-002  units  wrong" in out
    assert "Strict documents, key fields: 66.7% (2/3)" in out


def test_cache_hit_miss_and_refresh(data, cache, capsys):
    fake = FakeExtractor(data)
    run(["--live"], data, cache, fake)
    assert len(fake.calls) == 3
    run(["--live"], data, cache, fake)
    assert len(fake.calls) == 3  # served from the cache
    assert "LLM calls: 0, cache hits: 3" in capsys.readouterr().out
    run(["--live", "--refresh"], data, cache, fake)
    assert len(fake.calls) == 6
    # A different model is a different answer.
    run(["--live", "--model", "other-model"], data, cache, fake)
    assert len(fake.calls) == 9


def test_cached_result_scores_the_same(data, cache, capsys):
    fake = FakeExtractor(data)
    run(["--live"], data, cache, fake)
    first = capsys.readouterr().out
    run(["--live"], data, cache, fake)
    second = capsys.readouterr().out
    strict = "Strict documents, all fields: 100.0% (3/3)"
    assert strict in first and strict in second


def test_ocr_sidecar_is_part_of_the_cache_key(data, cache):
    fake = FakeExtractor(data)
    run(["--live"], data, cache, fake)
    (data / "synthetic-001.ocr.txt").write_text(SECRET_OCR)
    # The sidecar would make check_dataset refuse; ocr from the raw folder is the
    # real path, so test the lookup itself.
    label = load_labels(data)[0]
    assert live.read_ocr(label, [data]) == SECRET_OCR
    assert live.read_ocr(label, []) == ""
    image = (data / label.image).read_bytes()
    assert live.cache_path(cache, image, SECRET_OCR, "m") != live.cache_path(cache, image, "", "m")


def test_corrupt_cache_entry_is_a_miss(data, cache):
    fake = FakeExtractor(data)
    run(["--live"], data, cache, fake)
    for path in cache.glob("*.json"):
        path.write_text("{not json")
    run(["--live"], data, cache, fake)
    assert len(fake.calls) == 6


def test_failed_document_scores_zero_and_is_not_cached(data, cache, capsys):
    good = FakeExtractor(data)

    def flaky(image, ocr):
        if image == (data / "synthetic-003.png").read_bytes():
            raise LLMRequestError(SECRET_ERROR)
        return good(image, ocr)

    run(["--live"], data, cache, flaky)
    out = capsys.readouterr().out
    assert "synthetic-003  LLMRequestError" in out
    assert "Strict documents, all fields: 66.7% (2/3)" in out
    assert SECRET_ERROR not in out
    assert len(list(cache.glob("*.json"))) == 2


def test_missing_credentials_exit_nonzero(data, cache, monkeypatch, capsys):
    monkeypatch.setattr(live, "api_key", lambda: None)
    monkeypatch.setattr("evals.run.api_key", lambda: None)
    assert run(["--live"], data, cache) == 2
    captured = capsys.readouterr()
    assert "no API key" in captured.err and captured.out == ""


def test_complete_cache_needs_no_key(data, cache, monkeypatch):
    run(["--live"], data, cache, FakeExtractor(data))
    monkeypatch.setattr("evals.run.api_key", lambda: None)
    # No extractor given: the real one would need a key, but nothing is missing.
    assert run(["--live"], data, cache) == 0
    assert run(["--live", "--refresh"], data, cache) == 2


def test_stub_is_unchanged_and_needs_no_key(monkeypatch, capsys):
    monkeypatch.setattr("evals.run.api_key", lambda: None)
    assert main(["--stub"]) == 0
    assert "NOT an accuracy measurement" in capsys.readouterr().out


def test_live_options_rejected_with_stub():
    with pytest.raises(SystemExit):
        main(["--stub", "--refresh"])


def test_refuses_dataset_with_unredacted_image(data, cache, capsys):
    import json

    path = data / "synthetic-001.json"
    label = json.loads(path.read_text())
    label.update(synthetic=False)
    label["fields"].update(reference_number=None, consumer_number=None)
    path.write_text(json.dumps(label))
    fake = FakeExtractor(data)
    assert run(["--live"], data, cache, fake) == 1
    assert fake.calls == []
    assert "refused" in capsys.readouterr().err


def test_checks_summary_and_false_alarm(data, cache, capsys):
    # A wrong GST read makes the extracted components stop adding up, while the
    # label's charges still do: the check fires on a consistent bill.
    # components_sum is "unsure" unless all seven charges were read, so every
    # bill gets explicit zeros for the two the synthetic bills often omit.
    overrides = {
        label.id: {n: "0.00" for n in ("arrears", "meter_rent") if getattr(label.fields, n) is None}
        for label in load_labels(data)
    }
    overrides["synthetic-001"]["gst"] = "1.00"

    run(["--live"], data, cache, FakeExtractor(data, **overrides))
    out = capsys.readouterr().out
    assert "3 documents checked" in out
    row = next(line for line in out.splitlines() if line.strip().startswith("components_sum"))
    assert row.split()[1:] == ["2", "1", "0"]
    assert "synthetic-001  components_sum" in out


def test_components_add_up_follows_the_label(data):
    label = load_labels(data)[0]
    assert live.components_add_up(label)
    broken = label.model_copy(
        update={"fields": label.fields.model_copy(update={"gst": "1.00"})}
    )
    assert not live.components_add_up(broken)
    none = label.model_copy(
        update={"fields": label.fields.model_copy(update={"amount_within_due_date": None})}
    )
    assert not live.components_add_up(none)


def test_report_never_prints_values_quotes_or_text(data, cache, capsys, tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "synthetic-001.ocr.txt").write_text(SECRET_OCR)
    monkeypatch.setattr("evals.run.RAW_DIR", raw)
    wrong = {"synthetic-001": {"gst": "7654.32", "due_date": "2031-05-06"}}
    run(["--live"], data, cache, FakeExtractor(data, **wrong))
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert "synthetic-001  gst  wrong" in text  # the report did say something
    label = load_labels(data)[0]
    markers = [SECRET_QUOTE, SECRET_OCR, "7654.32", "2031-05-06", "7654", "2031"]
    markers += [label.fields.gst, label.fields.due_date, label.fields.company]
    for marker in markers:
        assert marker not in text


def test_cache_round_trip_keeps_values(data, cache):
    label = load_labels(data)[0]
    original = DocumentExtraction(bill=bill_from(label), skipped=2)
    path = cache / "x.json"
    live._store(path, original)
    assert live._load(path) == original
