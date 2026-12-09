# Kaghaz AI

Upload an electricity/gas bill, rent agreement or bank statement. Kaghaz AI explains it in simple Urdu: what is in it, the last date, and whether any charge does not add up. Then it reminds you before the due date.

**Status:** early development. The plan is in [PLAN.md](PLAN.md).

- **Built on** [Paperless-ngx](https://github.com/paperless-ngx/paperless-ngx), run unmodified, with an AI layer that talks to it through its API.
- **Pipeline:** OCR → vision-LLM field extraction into typed schemas → consistency checks with evidence → Urdu explanation → reminders (Telegram, email).
- **Evals:** field-level accuracy on a redacted set of real bills. Target: ≥ 94% on 200 bills. Results appear here only once they are measured.

Built by an agent team. See `.claude/` and [CLAUDE.md](CLAUDE.md).

License: GPL-3.0.
