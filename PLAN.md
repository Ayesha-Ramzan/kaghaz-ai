# Kaghaz AI: plan

Upload an electricity/gas bill, rent agreement or bank statement. Kaghaz AI explains it in simple Urdu: what it says, the last date, and whether any charge looks wrong. Then it sends a reminder before the due date.

Status: planning (2026-12-09). Owner: Ayesha Ramzan.

## 1. Problems found in the idea, and how this plan resolves them

| # | Problem | Resolution |
|---|---|---|
| 1 | **Forking Paperless-ngx** means maintaining a large Django + Angular + Celery codebase and rebasing on every upstream release. It is GPL-3.0, so a distributed fork must stay GPL-3.0. Paperless-ngx has no plugin API for AI. | Run Paperless-ngx **unmodified** in Docker as the storage, OCR and search layer. Build Kaghaz as a companion service that talks to it through the REST API, the same proven pattern as paperless-gpt and paperless-ai. Fork only if the API cannot do something we need. Our repo is licensed GPL-3.0 as well, so code can move into a fork later. |
| 2 | **Urdu OCR is weak.** Tesseract is the worst system on Urdu Nastaliq in the 2025 Urdu newspaper OCR benchmark. | Bills are mostly printed English, so Paperless OCR (English) is good enough for search. Field extraction reads the **page image with a vision LLM** plus the OCR text, because invoice benchmarks show direct multimodal extraction generally beats text-only parsing. The Urdu we *produce* is generated text, not OCR. |
| 3 | **"Ghalat charge"** cannot be proven without current tariffs. Tariffs, FPA and late-fee rules change monthly and differ by company: K-Electric publishes 5% then 10% late fees, and grace periods differ (3 vs 7 days). | v1 detects **inconsistencies with evidence**: components that don't add up, units ≠ present − previous reading, an after-due amount that is not a plausible surcharge, unexplained arrears, and big jumps vs the user's earlier bills. Every finding shows its arithmetic and a confidence, and says "unsure" when unsure. Tariff-slab checking comes later, from a versioned tariff table with its source. |
| 4 | **"94% on 200 bills"** needs 200 real bills, which contain CNIC numbers, names, addresses and account numbers. | Collect with consent from family and friends. A redaction tool blurs personal fields before anything enters git, and the unredacted originals never leave the owner's machine. Labels follow a written format. 94% is the **target**. The README reports only what the eval measured, with the dataset size and commit. |
| 5 | **Four document types at once** is too wide for v1. | Phases: electricity bills (LESCO, K-Electric, etc.) → gas bills (SNGPL, SSGC) → rent agreements → bank statements. Each type gets its own schema, its own eval slice and its own accuracy number. |
| 6 | **Reminders:** the WhatsApp Business API costs money and needs approval. | Discord webhook first (free, simple, owner decision), plus email. WhatsApp later behind the same delivery interface. Reminders are idempotent and use Asia/Karachi time. |
| 7 | **Privacy:** documents go to an LLM API. | Shown clearly in the UI. The model is configurable, so a local model can be used. No document text or images are written to logs. Self-hosted by default. |
| 8 | **Urdu rendering** (RTL, Nastaliq) breaks easily on phones. | Noto Nastaliq Urdu, `dir="rtl"`, and a 360 px phone check in every web PR. Roman Urdu is offered as a toggle. |

## 2. Architecture

```
 phone/web ──► web (Next.js) ──► api (FastAPI) ──► Paperless-ngx (Docker, unmodified)
                                   │   ▲              storage · OCR · search · tags
                                   ▼   │
                             extract pipeline ──► LLM (vision + structured output)
                     classify → extract (schema) → checks → Urdu explanation
                                   │
                              DB (SQLite → Postgres) ──► reminders (Discord, email)
 evals: redacted dataset + labels ──► eval runner ──► report (per field, per document)
```

- A document is uploaded through our API, which stores it in Paperless (`post_document`), waits for OCR, then runs extract.
- Results live in our DB, keyed by the Paperless document id. Key fields are mirrored to Paperless custom fields (due date, amount, type), so Paperless search works too.
- Stack: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy plus Alembic, APScheduler, httpx, the Gemini Developer API (model configurable, default `gemini-3.8-flash`), Next.js plus Tailwind, Docker Compose.

## 3. Team (workflow from agentflow)

| Agent | Owns | Does |
|---|---|---|
| orchestrator | `CLAUDE.md`, `.claude/`, `kb/`, `docs/`, `PLAN.md`, `docker-compose.yml`, `pyproject.toml` | plans, writes issues, reviews, merges |
| extract | `kaghaz/extract/`, `kaghaz/schemas/`, `kaghaz/checks/`, `kaghaz/llm.py` | schemas, extraction, checks, Urdu explanation |
| api | `kaghaz/api/`, `kaghaz/paperless/`, `kaghaz/db/`, `kaghaz/reminders/`, `kaghaz/config.py` | backend, Paperless sync, DB, reminders |
| web | `web/` | the UI |
| evals | `evals/`, `.github/workflows/` | redaction, labels, eval runner, CI |

## 4. Milestones

**M0: Skeleton (this week)**
- Orchestrator: repo, `pyproject.toml`, `docker-compose.yml` (Paperless-ngx + Redis + Postgres for Paperless), `.env.example`.
- #1 extract: electricity bill schema + `llm.py` structured-output wrapper + offline fixture tests.
- #2 api: Paperless client (upload, poll task, fetch document, page image) against a fake server + FastAPI skeleton (`/health`, `/documents` upload).
- #3 evals: label format, redaction tool, 10 synthetic sample bills with labels, eval runner skeleton that scores a stub.
- #4 web: Next.js skeleton, upload page, document page with an RTL Urdu panel (mock data).

**M1: Electricity bills end to end**
- Extraction of all key fields for electricity bills, consistency checks, Urdu explanation.
- Upload → result in the UI; due-date reminder through Discord.
- Eval on ≥ 50 redacted real bills, with a baseline number published.

**M2: Gas bills + quality to target**
- SNGPL/SSGC schema; history jump check across a user's bills.
- Eval on 200 bills (electricity + gas); iterate prompts and preprocessing toward ≥ 94% per-field accuracy; error analysis in the report.

**M3: Rent agreements + bank statements**
- Rent: parties, rent amount, increase clause, period, deposit, notice; reminders for rent day and renewal; Q&A over the agreement (RAG over Paperless OCR text with citations).
- Bank statements: account summary, fees and charges detector, recurring payments.

**M4: Polish and demo**
- Roman Urdu toggle, WhatsApp channel (optional), deployment guide, demo video, README with eval results.

## 5. Definition of done (every task)

Acceptance criteria pass with automated tests. No real documents in git. Money as Decimal. Verified by the orchestrator in a review worktree before a squash merge.

## Sources (research 2026-12-09)

- Paperless-ngx: https://github.com/paperless-ngx/paperless-ngx · docs: https://docs.paperless-ngx.com/development/
- Companion pattern: https://github.com/icereed/paperless-gpt · https://cdn.jsdelivr.net/gh/clusterzx/paperless-ai@main/README.md
- Urdu OCR benchmark: https://arxiv.org/abs/2505.13943 · low-resource LLM OCR: https://arxiv.org/abs/2412.16119v1
- Invoice extraction (vision vs text): https://arxiv.org/html/2509.04469v1 · metrics: https://arxiv.org/html/2510.15727v1
- Bills: https://ke.com.pk/?p=3895 · https://power.gov.pk/Detail/YThmNWQ5OGQtZGY5NC00NDk0LTgzN2MtZThhZTEzMTY5NTg2 · https://suigas.com.pk/blog/how-to-read-sui-gas-bill
