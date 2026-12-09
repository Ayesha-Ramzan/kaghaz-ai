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
- `kaghaz/extract/render.py`: `render_pdf`, `normalize_image`, `RenderError`; in memory only, long side capped at `MAX_SIDE` (2000 px).
- `kaghaz/extract/document.py`: `extract_document` and `DocumentExtraction`, the entry point for the api.
- `kaghaz/checks/findings.py`: `Finding`, `Evidence`, `EvidenceItem`.
- `kaghaz/checks/electricity.py`: `run_checks` and the four checks (units, components, surcharge, arrears).
- `tests/extract/`: offline tests; `conftest.py` has the fake client and a synthetic bill, `pdfs.py` builds PDFs and images in code.

## Public interfaces
- `kaghaz.extract.extract_document(content: bytes, content_type: str, ocr_text: str, *, client=None, model=None) -> DocumentExtraction`: a frozen result with `.bill` (`ElectricityBill`) and `.skipped` (int, pages after the 4-page cap that were never read; 0 for images). The api should tell the user when `skipped > 0`. `application/pdf` is rendered; `image/jpeg` and `image/png` are one page; anything else raises `ValueError` before any LLM call. Raises `RenderError` for unreadable files, then the errors of `extract_electricity`.
- `kaghaz.extract.render.render_pdf(content, *, max_pages=4, dpi=150) -> RenderedPages`: a `list[bytes]` of PNGs with a `skipped` count of pages after `max_pages` (the model never sees them; the page count is logged, nothing else). `RenderError` for non-PDF, password-protected, zero-page and corrupt files, with a fixed message and no cause.
- `kaghaz.extract.extract_electricity(images: Sequence[bytes], ocr_text: str, *, client=None, model=None) -> ElectricityBill`. Images are PNG/JPEG/WEBP/GIF, one per page (not PDF). Raises `ValueError` (no or unsupported image) or `kaghaz.llm.LLMError`.
- `kaghaz.llm.extract_structured(images, text, schema, prompt, *, client=None, model=None)`. Errors: `LLMRequestError`, `LLMRefusalError`, `LLMOutputError`.
- `kaghaz.schemas.ElectricityBill`: 18 `Field`s, each `value`, `evidence {page, quote}`, `missing_reason`. Money and quantities are `Decimal`; `billing_month` is the first of the month.
- Config: `KAGHAZ_MODEL` (default `claude-sonnet-5-5`) and the SDK's usual credentials.

- `kaghaz.checks.run_checks(bill: ElectricityBill) -> list[Finding]`: pure, no I/O or logging, fixed order: `units_match`, `components_sum`, `late_surcharge`, `arrears_present` (omitted when arrears are zero). A `Finding` has `code`, `severity` (info|warning|problem), `status` (flagged|ok|unsure), `confidence`, `title` and `evidence` (`items` with field, value text, page, quote; `arithmetic` text; `missing_fields` names). `model_dump(mode="json")` gives money as decimal strings. Tolerance `MONEY_TOLERANCE` = Rs 1; surcharge band `SURCHARGE_MAX_PCT` = 25.

## Verify
- `.venv/bin/python -m pytest tests/extract -q`
- `.venv/bin/python -m compileall -q kaghaz/`

## Gotchas
- Structured output allows at most 16 union-typed parameters, so the wire schema is all-required strings with empty meaning absent.
- `claude-sonnet-5-5` rejects forced `tool_choice`; use `output_config.format`.
- A value is dropped (with a reason) unless its quote shows it. `evidence` may be set while `value` is `None`.
- pdfium (`pypdfium2`) is a native, non-thread-safe library parsing untrusted files in-process; `render_pdf` holds a lock. A page's scale is capped before rendering so a huge declared page size cannot exhaust memory.
- Phone photos carry an EXIF rotation flag; `normalize_image` applies it, or the page is read sideways.
- The first `max_pages` (4) pages are read; amounts on later pages are missed and `skipped` says so. The api should tell the user.
- A check lacking any input is `unsure`, never `ok`. `components_sum` needs all seven components, so a bill that simply does not print meter rent is `unsure`: the schema cannot tell "not printed" from "unreadable" (follow-up: a structured flag).
- Surcharge compares the exact implied rate, not the rounded one shown; no rate is treated as the truth (hard-won rules).
- Units: backwards readings (rollover/replacement) and units that are a multiple of the reading difference (multiplying-factor meters) are `unsure`, not flagged.
- Findings hold bill values and quotes; the app may store them, nothing here logs them. The model's `missing_reason` text is not copied into findings.
- Quotes are checked against themselves, not against the page: a model that invents both is not caught. Checks and evals must cover that.
