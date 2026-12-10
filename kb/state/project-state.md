---
type: state
owner: orchestrator
updated: 2026-12-11
---
# Project state

- Phase: **M1 electricity bill flow** (see PLAN.md §4).
- Done: repo + team workflow + plan; #1 extract schema + LLM wrapper (PR #5); #2 api skeleton + Paperless client (PR #6); #3 evals: redaction tool, label format, 10 synthetic bills, stub eval runner, CI (PR #7); #4 web: Next.js upload + Urdu document page with sample/mock mode (PR #8); #10 extract: PDF rendering + extract_document (PR #12); #13 skipped pages surfaced (PR #14); #11 api extraction wired, fields + skipped_pages on GET (PR #16); #15 consistency checks (PR #18); #17 web real fields (PR #19); #21 api findings (PR #23); #22 evals live runner (PR #26); #20 extract not-printed charge lines (PR #28); #24 api Discord reminders (PR #29); `.env.example` switched to `DISCORD_WEBHOOK_URL` + `KAGHAZ_API_TOKEN`.
- In flight: #25 web (findings UI).
- Owner rule (2026-12-11): run only **one agent at a time** (`team up <one agent>`).
- Local branch `codex/document-workflows` (main checkout, commit 48780b5 + uncommitted README/docker-compose/.env.example edits + `web/docs/kaghaz-mobile-demo.mp4`) holds owner/Codex work that overlaps #20/#24/#25 and adds gas/rent/bank flows. **Do not delete or switch away from it destructively**; the orchestrator works in `.claude/worktrees/lead`. Integrating it is an open owner decision.
- Next up: after #25, decide with the owner how to bring in `codex/document-workflows`; verify the app with configured Paperless, Anthropic and Discord; M1 baseline on ≥50 consented, redacted bills. `PLAN.md` still says Telegram (docs fix).
- Decisions: Paperless-ngx unmodified + companion service (not a fork); vision-LLM extraction; v1 "wrong charge" = consistency checks with evidence; Discord webhook reminders first (owner decision, replaces Telegram); electricity bills first.
- Owner to provide: real bills for the eval set (with consent), API key in `.env`, Discord webhook URL (server settings -> Integrations -> Webhooks).
