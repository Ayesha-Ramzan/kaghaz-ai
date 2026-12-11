# Kaghaz AI

Kaghaz AI reads Pakistani electricity and gas bills, rent agreements, and PKR bank statements. Select the document type when uploading. The app shows extracted details, source quotes, and summaries in Urdu and Roman Urdu.

Built on [Paperless-ngx](https://github.com/paperless-ngx/paperless-ngx), run unmodified, for storage, OCR and search; Kaghaz AI talks to it through its API.

- Utility bills show due dates, payable amounts and consistency checks. Gas bills include the printed MMBTU and compare it with the previous month's bill for the same provider and account when both are available.
- Rent agreements show rent, term, deposit and clauses. Ask a question on the agreement page to see an answer with quoted OCR excerpts where available.
- Bank statements show balances, printed totals, fee entries and possible monthly payments found within the statement.

## Run locally

From the repository root, copy the environment templates. Generate a random key with `openssl rand -hex 32` and put it in `PAPERLESS_SECRET_KEY` in `.env` before starting Paperless.

```sh
cp .env.example .env
cp web/.env.example web/.env.local
```

```sh
docker compose up -d
docker compose exec paperless createsuperuser
python3.12 -m venv .venv
.venv/bin/pip install -e '.[dev]'
```

Sign in to Paperless at `http://localhost:8010` and put its API token in `PAPERLESS_TOKEN` in `.env`. Set `GEMINI_API_KEY` with a [Google AI Studio key](https://aistudio.google.com/apikey). The default model is `gemini-3.8-flash`. Set `KAGHAZ_MODEL` to another Gemini model with image input and structured output if needed. Generate a separate token with `openssl rand -hex 32` and put the same value in `KAGHAZ_API_TOKEN` in both environment files.

```sh
.venv/bin/alembic -c migrations/alembic.ini upgrade head
.venv/bin/uvicorn --factory kaghaz.api.main:create_app --host 127.0.0.1
```

In a second terminal, from the repository root, run:

```sh
npm --prefix web ci
npm --prefix web run dev
```

Open `http://localhost:3000`. The sample bill is available without an API key. Real uploads accept PDF, JPG and PNG. The web server uses a shared API token for a single-user local install. Keep it on loopback or put it behind access control. Uploaded files are stored in Paperless, and Gemini receives the document images and OCR text.

The **Kaghaz Assistant** button opens on Upload, History and document pages. Choose a processed document to ask a question by message or dictate one in **Voice** mode. Gemini receives the question and the selected document's OCR text, and the answer includes excerpts from that document. The browser asks for microphone access and may use its speech service. You can edit the transcript before sending. Voice capture and playback depend on the browser and its installed languages.

### Optional integrations

- Create a webhook in a private Discord channel under **Edit Channel → Integrations → Webhooks**, then copy its URL into `DISCORD_WEBHOOK_URL` in `.env`. Reminders can include the company, bill month, due date and amount. By default they are scheduled for 09:00 Asia/Karachi three days before the due date and on the due date. Rent reminders require a printed monthly payment day and lease dates. The renewal reminder uses the lease end date. The bearer-protected `GET /reminders` lists the schedule and sent status. Keep the API running for delivery.
- To copy results to Paperless, create custom fields of type Date (due date), Monetary (amount) and Text (document type). Set their IDs in `PAPERLESS_DUE_DATE_FIELD_ID`, `PAPERLESS_AMOUNT_FIELD_ID` and `PAPERLESS_TYPE_FIELD_ID` as needed. Give the Paperless API token permission to edit the document.

## Verification and roadmap

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m evals.run --stub
npm --prefix web test
npm --prefix web run lint
npm --prefix web run build
```

The repository includes synthetic fixtures for all four document types. A real-bill baseline requires at least 50 consented, redacted and labelled electricity bills. The 94% target on 200 real electricity and gas bills remains unmeasured. See the [eval guide](evals/README.md) and [project plan](PLAN.md) for dataset preparation and remaining milestones.

Built by an agent team. See `.claude/` and [CLAUDE.md](CLAUDE.md).

License: GPL-3.0.
