---
type: state
owner: orchestrator
updated: 2026-12-09
---
# Project state

- Phase: implementation spans the M1–M3 application flows and the Roman Urdu part of M4. Live services and real-document accuracy still need verification.
- Done: repo + team workflow + plan; #1 extract schema + LLM wrapper (PR #5); #2 api skeleton + Paperless client (PR #6); #3 evals: redaction tool, label format, 10 synthetic bills, stub eval runner, CI (PR #7); #4 web: Next.js upload + Urdu document page with sample/mock mode (PR #8); #10 extract: PDF rendering + extract_document (PR #12); #13 skipped pages surfaced (PR #14); #11 api extraction wired, fields + skipped_pages on GET (PR #16); #15 consistency checks (PR #18); #17 web real fields (PR #19); #21 api findings (PR #23); #22 evals live runner (PR #26).
- Implemented in the working tree: #20 absent charge handling, #24 Discord scheduling and delivery, #25 findings on the real document view, Urdu explanation from extracted values, optional Paperless field sync and web CI.
- Added locally: SNGPL/SSGC gas bills with a same-account previous-month check, rent extraction with cited OCR questions and rent/renewal reminders, and PKR statements with balance, fee and possible recurring-payment checks. Each type has synthetic eval fixtures and a separate report.
- Next up: verify the app with configured Paperless, Anthropic and Discord, then use the eval runner on at least 50 consented and redacted electricity bills for the M1 baseline. The 200-bill target needs consented electricity and gas examples.
- Decisions: Paperless-ngx unmodified + companion service (not a fork); vision-LLM extraction; v1 "wrong charge" = consistency checks with evidence; Discord webhook reminders first (owner decision, replaces Telegram); electricity bills first.
- Owner to provide: real bills for the eval set (with consent), API key in `.env`, Discord webhook URL (server settings -> Integrations -> Webhooks).
