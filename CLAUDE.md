# CLAUDE.md

**Kaghaz AI** reads Pakistani household documents (electricity/gas bills, rent agreements, bank statements), explains them in simple Urdu, flags charges that do not add up, and reminds the user before due dates. The plan and the reasons behind it are in `PLAN.md`.

## How we work

The owner writes Roman Urdu: reply in simple Roman Urdu with a clear recommendation. Code, docs, issues, PRs and commits are in English.

**The team.** One **orchestrator** session (main checkout, `main`) and four module agents: **extract**, **api**, **web** and **evals**. Each is its own Claude Code session in its own worktree (`.claude/worktrees/<name>` on `agent/<name>`). An agent edits only the paths it owns (`.claude/team/roster.json`, enforced by hooks) and reaches `main` only through a reviewed, squash-merged PR. Your SessionStart briefing says which role you are. Protocol: `.claude/rules/team-protocol.md`.

**If you are the orchestrator:** your persona (`.claude/team/personas/orchestrator.md`) governs. Turn decisions into task packets (`/assign-task`), review (`/review-pr`), merge (`/merge-pr`). Do not write module code. Run `/orient` at session start.

**If you are a module agent:** the task packet *is* the approved plan. Follow `/task-start` → work → `/verify` → `/ship-pr`. Use `/conflict-report` instead of guessing.

## Privacy rules (non-negotiable)

- Real documents never enter git. Eval images are redacted first (`evals/`), and originals stay in `evals/raw/` (gitignored) or outside the repo.
- No document text, images or personal data (CNIC, names, addresses, account/reference numbers) in logs, test output, issues or PRs.
- Documents go only to the LLM provider configured in `.env`.

## Architecture in one breath

Paperless-ngx runs **unmodified** in Docker (storage, OCR, search). Our FastAPI service (`kaghaz/api`) uploads documents to Paperless, then the extract pipeline (`kaghaz/extract`: classify → typed schema → checks → Urdu explanation) reads the page image with a vision LLM plus the OCR text. Results go to our DB, keyed by the Paperless document id. Reminders go out via Telegram and email. The Next.js UI lives in `web/`, and evals live in `evals/`.

## Hard-won knowledge

`.claude/rules/hard-won-documents.md` (OCR, bill fields, late fees, what "wrong charge" means in v1, Paperless license, eval metrics).

## Commands

- Python: `python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev]'`, then `.venv/bin/python -m pytest`
- Paperless: `docker compose up -d` (UI on http://localhost:8010)
- Web: `cd web && npm install && npm run dev`

@kb/state/project-state.md
