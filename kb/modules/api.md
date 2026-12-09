---
type: module
owner: api
updated: 2026-12-09
---
# Module: api

## Code map
- `kaghaz/config.py`: `Settings` (env + `.env`), `get_settings()`.
- `kaghaz/api/main.py`: `create_app()`, routes, bearer auth, body-size limit, `finish_ingest` (background: OCR wait, then `extract_document` and `run_checks`; resumed at startup).
- `kaghaz/paperless/client.py`: `PaperlessClient` (REST API v10) and typed errors.
- `kaghaz/db/`: `Document` model, `make_sessionmaker()`.
- `migrations/`: Alembic (`alembic.ini` lives inside it).
- `tests/api/`: fake Paperless with respx (`conftest.py`).

## Run
- `.venv/bin/alembic -c migrations/alembic.ini upgrade head` (required before first start)
- `.venv/bin/uvicorn --factory kaghaz.api.main:create_app`

## Public interfaces

### HTTP contract (for web)
All routes except `/health` need `Authorization: Bearer <KAGHAZ_API_TOKEN>`. There is no CORS setup: call the API from the Next.js server so the token never reaches the browser.

| Route | Success | Errors |
|---|---|---|
| `GET /health` | 200 `{"status":"ok"}` | |
| `POST /documents` (multipart field `file`; pdf, jpg, png; max 10 MiB) | 202 Document | 401, 411, 413, 415, 422 (no `file`), 502 (Paperless), 503 (token unset) |
| `GET /documents/{id}` | 200 Document | 401, 404, 503 |

Document:
```json
{"id": 1, "paperless_id": 42, "type": "electricity_bill", "status": "ready", "error": null,
 "created_at": "2026-12-09T10:00:00Z", "skipped_pages": 0, "findings": [],
 "fields": {"company": {"value": "LESCO", "evidence": {"page": 1, "quote": "LESCO"}, "missing_reason": null},
            "due_date": {"value": null, "evidence": null, "missing_reason": "not printed"}}}
```
- `status`: `processing` → `ready` | `failed`. Poll `GET /documents/{id}` while `processing`. `ready` only after extraction succeeded.
- `error` (only when `failed`): `ocr_failed`, `ocr_timeout`, `duplicate`, `paperless_error`, `extract_failed` (unreadable file, unsupported type or LLM error; the file and OCR text stay in Paperless), `internal_error`.
- `paperless_id` is set once OCR is done, also when extraction then fails. `type` is `electricity_bill` when `ready`, else null.
- `fields`: null until `ready`; then one entry per `ElectricityBill` field (18, key = field name), each `{value, evidence: {page, quote} | null, missing_reason}`. A present value has evidence and no reason; a missing one has a reason. Money and quantities are decimal strings (`"12345.50"`), dates are `YYYY-MM-DD`, `billing_month` is the first of the month.
- `skipped_pages`: PDF pages after the first 4 that were never read; warn the user when above 0.
- `findings`: the consistency checks' answers, in the checks module's fixed order (`units_match`, `components_sum`, `late_surcharge`, `arrears_present` when arrears are non-zero). `[]` while processing, when failed, and for rows from before checks existed. Each finding:
  ```json
  {"code": "components_sum", "severity": "problem", "status": "flagged", "confidence": "high",
   "title": "The charges do not add up to the amount payable",
   "evidence": {"items": [{"field": "energy_charges", "value": "1000", "page": 1, "quote": "1,000"}],
                "arithmetic": "1000 = 1000 + 0 + ...; the bill's amount within the due date is 5000; the bill asks for 4000 more than its charges add up to",
                "missing_fields": []}}
  ```
  - `severity`: `info` | `warning` | `problem`. `status`: `flagged` | `ok` | `unsure` (cannot decide; never shown as ok). `confidence`: `high` | `medium` | `low`.
  - `evidence.items[].value` is decimal text; `missing_fields` are field names only. `title` and `arithmetic` are English text.
  - If the checks crash, the document is still `ready` with its `fields` and `findings: []`; the cause is logged as the exception type only.
- Rows that became `ready` before extraction existed have `fields: null`; before checks existed, `findings: []`.

### Python
`PaperlessClient`: `upload(content, filename, content_type) -> task_id`, `wait_task(task_id, timeout=, interval=) -> doc_id`, `get_document(id)`, `download(id)` (original file), `set_custom_fields(id, {field_id: value})`.

## Verify
- `.venv/bin/python -m pytest tests/api -q`
- `.venv/bin/python -m compileall -q kaghaz/`

## Gotchas
- `/api/tasks/` in API v10 is paginated and reports the new id in `result_data.document_id`; v9 differs, so the version is pinned. Needs Paperless-ngx 3.x. Not yet checked against a live server (status casing is compared case-insensitively).
- `.venv` is shared with the main checkout, where `kaghaz` is installed editable. `python -m pytest` from the worktree imports the worktree's code; a bare `pytest` may not.
- `ocr_timeout` is final: if Paperless finishes later, the record stays `failed`.
- Resume at startup assumes a single server process. A row with a `paperless_id` skips the OCR wait and restarts at extraction (the LLM call is repeated).
- `extract_document` is blocking, so it runs in `asyncio.to_thread`; on shutdown the thread is not interrupted.
- Extraction errors are mapped to `extract_failed` without chaining or logging the cause: messages can come from parsing document content. Only `RenderError`, `ValueError` and `LLMError` from that one call get this code.
- `run_checks` runs right after extraction inside `extract_from_paperless`; findings are saved in the same write as the fields, so a document is never `ready` with fields but half its findings. Its failure is swallowed on purpose (findings are a bonus); a check bug shows only as an `ERROR checks crashed: <ExceptionType>` log line.
- Tests replace `kaghaz.api.main.extract_document` with a fake (`conftest.py`); no live LLM.
