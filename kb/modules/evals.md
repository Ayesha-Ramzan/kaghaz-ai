---
type: module
owner: evals
updated: 2026-12-09
---
# Module: evals

## Code map
- `evals/labels.py`: label model, field types, `check_dataset` (what may be committed)
- `evals/redact.py`: redaction CLI and its refusal rules
- `evals/score.py`: normalization, `KEY_FIELDS`, `score()`
- `evals/run.py`: report CLI, stub predictor, live report
- `evals/live.py`: `run_live`, on-disk cache (`evals/.cache/`), credentials, checks summary and false alarms
- `evals/make_synthetic.py`: generates `evals/data/synthetic-*`
- `evals/README.md`: how to add a real bill; metric definitions
- `.github/workflows/tests.yml`: pytest + stub eval

## Public interfaces
- `python -m evals.run --stub`; `--live [--refresh] [--model ID]` (exit 2 without a key and uncached bills)
- `python -m evals.redact SOURCE --manifest M --out evals/data/<id>.png`
- `score(labels, {doc_id: {field: value | None}})`; values may be printed strings, `Decimal` or `date`

## Verify
- `.venv/bin/python -m pytest tests/evals -q`
- `.venv/bin/python -m evals.run --stub`

## Gotchas
- `label_schema.json` is generated (`python -m evals.labels`); a test fails if it is stale, e.g. after `ElectricityBill` gains a field (also add it to `FIELD_TYPES`).
- Redaction fills boxes solid, not blur: blurred digits are recoverable.
- `synthetic: true` is trusted by `check_dataset`; reviewers must look at every new image.
- Cache key = image sha256 + model + sha of the extraction prompt and OCR text, so a prompt change never returns an old answer. Failures are not cached; a corrupt entry is a miss.
- Reports and errors carry ids, field names, check codes and counts only; a test plants markers to prove it. Failed documents are shown by error class, never message.
- `components_sum` is `unsure` unless all seven charges were read, so synthetic bills that omit meter rent or arrears show `unsure` (extract's known "not printed" gap).
- OCR sidecars `<id>.ocr.txt` belong in `evals/raw/`; one in `data/` makes the dataset check fail.
