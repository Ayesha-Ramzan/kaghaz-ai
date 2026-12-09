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
- `evals/run.py`: report CLI, stub predictor
- `evals/make_synthetic.py`: generates `evals/data/synthetic-*`
- `evals/README.md`: how to add a real bill; metric definitions
- `.github/workflows/tests.yml`: pytest + stub eval

## Public interfaces
- `python -m evals.run --stub` (`--live` reserved, exits 2)
- `python -m evals.redact SOURCE --manifest M --out evals/data/<id>.png`
- `score(labels, {doc_id: {field: value | None}})`; values may be printed strings, `Decimal` or `date`

## Verify
- `.venv/bin/python -m pytest tests/evals -q`
- `.venv/bin/python -m evals.run --stub`

## Gotchas
- `label_schema.json` is generated (`python -m evals.labels`); a test fails if it is stale, e.g. after `ElectricityBill` gains a field (also add it to `FIELD_TYPES`).
- Redaction fills boxes solid, not blur: blurred digits are recoverable.
- `synthetic: true` is trusted by `check_dataset`; reviewers must look at every new image.
