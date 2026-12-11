---
type: module
owner: api
updated: 2026-12-11
---
# Module: api

## Code map
- `kaghaz/config.py`: `Settings` (env + `.env`), `get_settings()`.
- `kaghaz/api/main.py`: `create_app()`, routes, bearer auth, body-size limit, `finish_ingest` (background: OCR wait, then `extract_document` and `run_checks`; resumed at startup).
- `kaghaz/api/gas_history.py`: picks the earlier gas bill for the `previous_month` finding. `kaghaz/api/paperless_sync.py`: optional custom field copy.
- `kaghaz/api/summary.py`: the history list's per-document summary.
- `kaghaz/paperless/client.py`: `PaperlessClient` (REST API v10) and typed errors.
- `kaghaz/db/`: `Document` and `Reminder` models, `make_sessionmaker()`.
- `kaghaz/reminders/`: `planner.py` (pure: send dates, message text, `KARACHI`), `service.py` (`plan_new_documents`, `send_due_reminders`, `run_tick`, `reminder_loop`), `notifier.py` (`Notifier` interface, `DiscordNotifier`, typed errors, log redaction).
- `migrations/`: Alembic (`alembic.ini` lives inside it).
- `tests/api/`: fake Paperless and fake Discord with respx (`conftest.py`, `test_reminders.py`).

## Run
- `.venv/bin/alembic -c migrations/alembic.ini upgrade head` (required before first start)
- `.venv/bin/uvicorn --factory kaghaz.api.main:create_app`

## Public interfaces

### HTTP contract (for web)
All routes except `/health` need `Authorization: Bearer <KAGHAZ_API_TOKEN>`. There is no CORS setup: call the API from the Next.js server so the token never reaches the browser.

| Route | Success | Errors |
|---|---|---|
| `GET /health` | 200 `{"status":"ok"}` | |
| `POST /documents` (multipart: `file` pdf, jpg, png, max 10 MiB; optional `document_type`) | 202 Document | 401, 411, 413, 415, 422 (no `file`, unknown or unsupported type), 502 (Paperless), 503 (token unset) |
| `GET /documents` (query `limit` 1-100, default 20; `before_id`; optional `type` one of the four document types) | 200 `{"items": [Row], "next_cursor": 12}`, newest first | 401, 422 (bad paging value or type), 503 |
| `GET /documents/{id}` | 200 Document | 401, 404, 503 |
| `POST /documents/{id}/questions` (JSON `{"question": "..."}`, 1-500 characters, not blank) | 200 `{"found": true, "answer": "...", "quotes": ["..."]}` | 401, 404, 409 (not a ready rent agreement), 422, 502 (Paperless or LLM), 503 |
| `GET /reminders` | 200 list of Reminder, by `send_on` then `id` | 401, 503 |

History list: pass `next_cursor` back as `before_id`; null means no older rows. Pass `type` to get one type's section (the cursor then pages within that type). Row:
```json
{"id": 13, "type": "electricity_bill", "status": "ready", "error": null, "created_at": "2026-12-09T10:00:00Z",
 "summary": {"title": "LESCO", "billing_month": "2026-11-01", "due_date": "2026-12-15", "amount": "12345.50", "flagged": 1}}
```
- `summary` is null unless `ready`. Its five keys are always present; each value is null when not read with evidence or not applicable. `flagged` counts findings with status `flagged`.
- Bills: company, billing month, due date, amount within the due date. Rent: title `"Rent agreement"`, `due_date` = lease end, `amount` = monthly rent. Bank: bank name, `billing_month` = statement start date (any day of the month), `amount` = closing balance (negative = overdrawn).
- Company and bank titles come from a list of recognized providers. For unrecognized titles the client shows the document type. The API returns ISO dates and decimal amounts with evidence, and leaves unrecognized values null.

Questions: the answer is simple Urdu, quotes are the agreement's own words; `found: false` has the answer `"not found in the agreement"` and no quotes. Nothing is stored or logged.

Reminder: `{"id": 1, "document_id": 1, "kind": "bill", "send_on": "2026-12-12", "sent": false}`; `kind` is `bill`, `rent` or `renewal`. It never carries amounts or bill values. `sent: false` also covers "no webhook configured", "waiting for 09:00" and "gave up after the retry cap".

Document:
```json
{"id": 1, "paperless_id": 42, "type": "electricity_bill", "status": "ready", "error": null,
 "created_at": "2026-12-09T10:00:00Z", "skipped_pages": 0, "findings": [],
 "fields": {"company": {"value": "LESCO", "evidence": {"page": 1, "quote": "LESCO"}, "missing_reason": null},
            "due_date": {"value": null, "evidence": null, "missing_reason": "not printed"}}}
```
- `status`: `processing` → `ready` | `failed`. Poll `GET /documents/{id}` while `processing`. `ready` only after extraction succeeded.
- `error` (only when `failed`): `ocr_failed`, `ocr_timeout`, `duplicate`, `paperless_error`, `extract_failed` (unreadable file, unsupported type or LLM error; the file and OCR text stay in Paperless), `internal_error`.
- `document_type` on upload: `electricity_bill` (default, also when sent empty), `gas_bill`, `rent_agreement` or `bank_statement`; any other value is a 422.
- Rent agreements have no findings. Bank findings: `statement_balance`, `statement_fees`, then `recurring_payment` per payee; evidence items with `field: "debit"` are statement rows. Debit rows themselves are not stored.
- `paperless_id` is set once OCR is done, also when extraction then fails. `type` is the type chosen at upload, never null. A file with nothing readable of that type is `failed` / `extract_failed`.
- `fields`: null until `ready`; then one entry per field of the type's schema (`ElectricityBill`, `GasBill`, `RentAgreement` or `BankStatement`, key = field name), each `{value, evidence: {page, quote} | null, missing_reason}`. A present value has evidence and no reason; a missing one has a reason. Money and quantities are decimal strings (`"12345.50"`), dates are `YYYY-MM-DD`, `billing_month` is the first of the month.
- `skipped_pages`: PDF pages after the first 4 that were never read; warn the user when above 0.
- `findings`: the consistency checks' answers, in the checks module's fixed order. Electricity: `units_match`, `components_sum`, `late_surcharge`, `arrears_present` (when arrears are non-zero or unread). Gas: `components_sum`, `late_surcharge`, `arrears_present` (same rule), then always `previous_month`, whose evidence items from the earlier bill also carry `document_id`. `[]` while processing, when failed, and for rows from before checks existed. Each finding:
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

### Config
- `GEMINI_API_KEY` and `KAGHAZ_MODEL` are read from `.env` by `Settings` and passed to extract. An empty key makes live extraction unavailable.
- `PAPERLESS_DUE_DATE_FIELD_ID`, `PAPERLESS_AMOUNT_FIELD_ID`, `PAPERLESS_TYPE_FIELD_ID`: optional Paperless custom field ids (positive; empty = unset). Create them in Paperless as Date, Monetary and Text (not Select). After a document is saved `ready`, values read with evidence are written there; other custom fields are kept. Failures only log `Paperless field sync failed (<code>)`.

### Reminders
- Delivery is a Discord webhook (`DISCORD_WEBHOOK_URL`; the URL is the secret). Unset: reminders are still planned and listed, nothing is sent, the app starts normally.
- Settings: `REMINDER_DAYS` (JSON, default `[3,0]`; 0 = the due day), `REMINDER_TICK_SECONDS` (60), `REMINDER_RETRY_SECONDS` (300), `REMINDER_MAX_ATTEMPTS` (5).
- Rules: send time is 09:00 `Asia/Karachi` (a constant, not the `TZ` env). Planned for a ready document with a due date that has evidence; a reminder whose 09:00 is already past when planned is skipped (so a bill ready on its due day after 09:00 gets none). Never sent once the due date has passed; sent late (after an outage) if the due date is still ahead, with the days left counted from today.
- Delivery: an attempt is counted before sending, `sent_at` is set only after Discord accepted. A failure retries after the gap (or Discord's `retry_after`, capped at 1 hour, if longer), at most `REMINDER_MAX_ATTEMPTS` attempts in all (429 counts); after that it stays unsent and an ERROR line says `gave up`.
- Kinds: `bill` (electricity and gas). `rent` and `renewal` need payment day, start and end date, all with evidence. Rent dates: this Karachi month and the next 2 (`RENT_MONTHS_AHEAD`), inside the lease, on `REMINDER_DAYS`; a day past the month's length means its last day. Renewal: before the end date on `RENEWAL_REMINDER_DAYS` (default `[30,7,0]`). A running lease is re-planned every tick (only missing rows are added) until it ends. Bank statements get none. Rent messages have the date and amount only, no names.
- The same lease uploaded twice gives two sets of reminders. There is no way yet to cancel them short of deleting the rows.
- `Notifier.send(text)` is the interface for a future email or WhatsApp sender.

## Verify
- `.venv/bin/python -m pytest tests/api -q`
- `.venv/bin/python -m compileall -q kaghaz/`

- `POST /documents/{id}/assistant` takes `{question, locale}` and answers from one ready document of any supported type. It returns `{found, answer, quotes}`. Quotes must appear in that document's OCR text. Locales are `en`, `ur` and `ur-Latn`.

## Gotchas
- `/api/tasks/` in API v10 is paginated and reports the new id in `result_data.document_id`; v9 differs, so the version is pinned. Needs Paperless-ngx 3.x. Not yet checked against a live server (status casing is compared case-insensitively).
- `.venv` is shared with the main checkout, where `kaghaz` is installed editable. `python -m pytest` from the worktree imports the worktree's code; a bare `pytest` may not.
- `ocr_timeout` is final: if Paperless finishes later, the record stays `failed`.
- Resume at startup assumes a single server process. A row with a `paperless_id` skips the OCR wait and restarts at extraction (the LLM call is repeated).
- `extract_document` is blocking, so it runs in `asyncio.to_thread`; on shutdown the thread is not interrupted.
- Extraction errors are mapped to `extract_failed` without chaining or logging the cause: messages can come from parsing document content. Only `RenderError`, `ValueError` and `LLMError` from that one call get this code.
- `run_checks` runs right after extraction inside `extract_from_paperless`; findings are saved in the same write as the fields, so a document is never `ready` with fields but half its findings. Its failure is swallowed on purpose (findings are a bonus); a check bug shows only as an `ERROR checks crashed: <ExceptionType>` log line.
- Reminders: single process (the loop is in the app lifespan; two processes would both send). A crash between Discord accepting a message and the `sent_at` commit sends that one reminder again on restart: webhooks have no idempotency key. `ZoneInfo("Asia/Karachi")` needs system tzdata (slim Docker images may lack it). The loop uses short synchronous SQLite calls on the event loop; only the webhook call is awaited.
- After an outage (or while no webhook was set) missed reminders are sent late, not dropped, as long as the due date is ahead; two can arrive together and both say how many days are left today. A wrong webhook URL (401, 403, 404) uses all attempts in about 25 minutes and leaves the reminders unsent even after the URL is fixed: reset with `UPDATE reminders SET attempts = 0, next_attempt_at = NULL WHERE sent_at IS NULL`. Stopping the server while a message is in flight uses that attempt and may repeat it.
- httpx logs full request URLs at INFO, so `notifier.py` adds a redaction filter on the `httpx` logger for the webhook URL and its secret path parts. Errors are raised without chaining (`from None`) and carry a status code only. Do not log `repr` of the notifier's settings or URL.
- `previous_month` is computed once, at ingest: uploading an older month later (or both at once) leaves it `unsure`. The newest upload of the previous month wins even if it is less readable than an older one. It imports the private `_account` / `_company` from `kaghaz.checks.gas` (to be replaced by a public `account_key`, #41).
- The sync is not retried: a restart between `ready` and the sync leaves Paperless without the fields.
- Tests replace `kaghaz.api.main.extract_document` with a fake (`conftest.py`); no live LLM.
