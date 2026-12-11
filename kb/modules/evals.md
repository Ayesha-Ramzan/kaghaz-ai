---
type: module
owner: evals
updated: 2026-12-11
---
# Module: evals

## Code map
- `evals/labels.py`: one label model per `doc_type`, `TYPES_BY_DOCUMENT`, `DATA_DIRS`, `NOT_PRINTED`, `check_dataset`
- `evals/redact.py`: redaction CLI and its refusal rules
- `evals/score.py`: normalization, `KEY_FIELDS_BY_TYPE`, `score()` (one type at a time)
- `evals/run.py`: report CLI, stub predictor, live report
- `evals/live.py`: `run_live`, on-disk cache (`evals/.cache/`), credentials, checks summary and false alarms
- `evals/make_synthetic.py`: generates the fixtures in `data/`, `gas_data/`, `rent_data/`, `bank_data/`
- `evals/README.md`: how to add a real bill; metric definitions
- `tests/evals/test_types.py`: per-type labels, scoring, live runs, not-printed
- `.github/workflows/tests.yml`: pytest + stub eval per type; `web` job

## Public interfaces
- `python -m evals.run --stub [--document-type T]`; `--live [--refresh] [--model ID]` (exit 2 without a key and uncached bills)
- `python -m evals.redact SOURCE --manifest M --out evals/<dataset folder>/<id>.png`
- `score(labels, {doc_id: {field: value | None}})`; values may be printed strings, `Decimal`, `date` or `NOT_PRINTED`

## Verify
- `.venv/bin/python -m pytest tests/evals -q`
- `.venv/bin/python -m evals.run --stub`, and again with `--document-type gas_bill`, `rent_agreement`, `bank_statement`

## Gotchas
- `label_schema.json` is generated (`python -m evals.labels`); a test fails if it is stale, e.g. after a schema gains a field (a non-money one also goes in `_COMMON`/`_SPECIFIC`, else it is scored as money).
- Redaction fills boxes solid, not blur: blurred digits are recoverable.
- `synthetic: true` is trusted by `check_dataset`; reviewers must look at every new image.
- Cache key = image sha256 + model + sha of the extraction prompt and OCR text, so a prompt change never returns an old answer. Failures are not cached; a corrupt entry is a miss.
- Reports and errors carry ids, field names, check codes and counts only; a test plants markers to prove it. Failed documents are shown by error class, never message.
- A null label field means unreadable; a charge line that is not on the document must also be in `not_printed`.
- OCR sidecars `<id>.ocr.txt` belong in `evals/raw/`; one in a dataset folder makes the dataset check fail.
