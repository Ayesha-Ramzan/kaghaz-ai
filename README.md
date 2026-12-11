# Kaghaz AI

Kaghaz AI reads Pakistani electricity and gas bills, rent agreements, and PKR bank statements. It shows the amount, dates and evidence from each document, with English and Urdu details and a Roman Urdu interface option. [Paperless-ngx](https://github.com/paperless-ngx/paperless-ngx) stores the files and runs OCR. Gemini extracts fields and answers questions about a selected document.

## See the app

![Kaghaz AI upload page with document types and the process button](web/docs/home-desktop.png)

| History and document details | Assistant |
| --- | --- |
| [History on mobile](web/docs/history-360.png) | [Messages](web/docs/assistant-messages-desktop.png) |
| [English and Urdu document details on mobile](web/docs/document-360.png) | [Calls](web/docs/assistant-calls-desktop.png) |

## Run locally

To see the sample bill without starting Paperless or configuring a Gemini key, install the web dependencies and open the app.

```sh
npm --prefix web ci
npm --prefix web run dev
```

Open [the app on port 3000](http://127.0.0.1:3000) and select **See a sample bill**.

### Enable real uploads

Run the following commands from the repository root. Create each template copy if it does not exist already.

```sh
cp -n .env.example .env
cp -n web/.env.example web/.env.local
python3.12 -m venv .venv
.venv/bin/pip install -e '.[dev]'
```

1. Generate a secret with `openssl rand -hex 32` and set `PAPERLESS_SECRET_KEY` in the root `.env`. Start Paperless with `docker compose up -d`, then create your local account with `docker compose exec paperless createsuperuser`.
2. Sign in to [Paperless on port 8010](http://127.0.0.1:8010). Copy the API token into `PAPERLESS_TOKEN` in the root `.env`.
3. Set `GEMINI_API_KEY` using your [Google AI Studio key](https://aistudio.google.com/apikey). The default model is `gemini-3.8-flash`. Set `KAGHAZ_MODEL` to a Gemini model that supports image input and structured output if needed.
4. Generate a separate secret with `openssl rand -hex 32`. Put the same value in `KAGHAZ_API_TOKEN` in both the root `.env` and `web/.env.local`. The web template points to the local API on port 8000.

Start the API and keep it running while using the app.

```sh
.venv/bin/alembic -c migrations/alembic.ini upgrade head
.venv/bin/uvicorn --factory kaghaz.api.main:create_app --host 127.0.0.1
```

Open the web app in a second terminal with `npm --prefix web run dev`. This setup uses a shared API token for one user. Keep the app on loopback or put it behind access control.

## Use Kaghaz AI

- **Upload.** Select electricity bill, gas bill, rent agreement, or bank statement. Choose a PDF, JPG or PNG up to 10 MB, then press **Process document**. The button shows progress and opens the English and Urdu details page once the document is ready. Earlier uploads are in **History**.
- **Messages.** Open **Ask assistant**, choose a processed document, and ask a question. Press **Enter** to send or **Shift+Enter** for a new line. Open **From the document** to see the passages cited by Gemini. Enable **Remember on this device** to keep the selected document's conversation in the current browser.
- **Calls.** The assistant opens on the **Calls** tab. Press **Start call** and allow microphone access. The browser transcribes your speech, Kaghaz sends the transcript to Gemini, and the browser reads the reply aloud. Press **End call** to stop. Voice availability depends on the browser and its supported languages.
- **App commands.** In either tab, try “Show History”, “Upload a gas bill”, “Open the sample bill”, or “Switch to Urdu”. For a question about a bill or statement, choose the relevant processed document.
- **Resize the assistant.** Drag any corner to adjust its size. The rest of the page remains usable while the panel is open.

Gemini receives the uploaded images and OCR text for extraction. The assistant sends your question and the selected document's OCR text. Kaghaz does not save voice recordings.

### Optional integrations

- **Discord reminders.** Create an incoming webhook in a private channel under **Edit Channel → Integrations → Webhooks**. Put its URL in `DISCORD_WEBHOOK_URL` in the root `.env` and restart the API. Keep the URL out of git. By default, reminders are scheduled at 09:00 Asia/Karachi three days before the due date and on the due date. The bearer-protected `GET /reminders` lists the schedule and sent status.
- **Paperless field sync.** To copy extracted results into Paperless, create custom fields for Date, Monetary and Text. Set their IDs in `PAPERLESS_DUE_DATE_FIELD_ID`, `PAPERLESS_AMOUNT_FIELD_ID` and `PAPERLESS_TYPE_FIELD_ID`. The Paperless API token needs permission to edit the document.

## Verification

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m evals.run --stub
npm --prefix web test
npm --prefix web run lint
npm --prefix web run build
```

The repository includes synthetic fixtures for all four document types. Measuring real-world accuracy requires at least 50 consented, redacted and labelled electricity bills for the first baseline. See the [evaluation guide](evals/README.md) and [project plan](PLAN.md).

License: GPL-3.0.
