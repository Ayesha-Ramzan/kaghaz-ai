---
type: module
owner: extract
updated: 2026-12-09
---
# Module: extract

## Code map
- `kaghaz/llm.py`: the only LLM call; structured output, one retry, typed errors, no content in logs.
- `kaghaz/schemas/fields.py`: `Field[T]` and `Evidence`.
- `kaghaz/schemas/parsing.py`: strict money, quantity, date and month parsers.
- `kaghaz/schemas/electricity.py`: `ElectricityBill`.
- `kaghaz/extract/electricity.py`: prompt, wire schema, wire-to-bill conversion.
- `tests/extract/`: offline tests; `conftest.py` has the fake client and a synthetic bill.

## Public interfaces
- `kaghaz.extract.extract_electricity(images: Sequence[bytes], ocr_text: str, *, client=None, model=None) -> ElectricityBill`. Images are PNG/JPEG/WEBP/GIF, one per page (not PDF). Raises `ValueError` (no or unsupported image) or `kaghaz.llm.LLMError`.
- `kaghaz.llm.extract_structured(images, text, schema, prompt, *, client=None, model=None)`. Errors: `LLMRequestError`, `LLMRefusalError`, `LLMOutputError`.
- `kaghaz.schemas.ElectricityBill`: 18 `Field`s, each `value`, `evidence {page, quote}`, `missing_reason`. Money and quantities are `Decimal`; `billing_month` is the first of the month.
- Config: `KAGHAZ_MODEL` (default `claude-sonnet-5-5`) and the SDK's usual credentials.

## Verify
- `.venv/bin/python -m pytest tests/extract -q`
- `.venv/bin/python -m compileall -q kaghaz/`

## Gotchas
- Structured output allows at most 16 union-typed parameters, so the wire schema is all-required strings with empty meaning absent.
- `claude-sonnet-5-5` rejects forced `tool_choice`; use `output_config.format`.
- A value is dropped (with a reason) unless its quote shows it. `evidence` may be set while `value` is `None`.
- Quotes are checked against themselves, not against the page: a model that invents both is not caught. Checks and evals must cover that.
