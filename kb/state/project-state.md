---
type: state
owner: orchestrator
updated: 2026-12-11
---
# Project state

- Phase: application flows done for electricity, gas, rent and bank (synthetic data only); next is live verification and the real-bill baseline (see PLAN.md §4).
- Done: repo + team workflow + plan; #1 extract schema + LLM wrapper (PR #5); #2 api skeleton + Paperless client (PR #6); #3 evals: redaction tool, label format, 10 synthetic bills, stub eval runner, CI (PR #7); #4 web: Next.js upload + Urdu document page with sample/mock mode (PR #8); #10 extract: PDF rendering + extract_document (PR #12); #13 skipped pages surfaced (PR #14); #11 api extraction wired, fields + skipped_pages on GET (PR #16); #15 consistency checks (PR #18); #17 web real fields (PR #19); #21 api findings (PR #23); #22 evals live runner (PR #26); #20 extract not-printed charge lines (PR #28); #24 api Discord reminders (PR #29); `.env.example` switched to `DISCORD_WEBHOOK_URL` + `KAGHAZ_API_TOKEN` (PR #30); #25 web findings with evidence (PR #31).
- Also done: #32 gas bills (PR #39); #33 rent + bank extract (PR #40); #34 api type on upload, gas, Paperless sync, LLM key from settings (PR #42); #35 api rent/bank, questions, rent + renewal reminders (PR #43).
- Also done: #36 web types, rent questions, Urdu summary (PR #44). #41 dropped (owner: no non-essential work).
- Also done: #37 evals per-type fixtures and reports, web CI job (PR #45); README updated for all four document types. The codex branch's work is fully ported; nothing is in flight. Owner (2026-12-11): the demo video `web/docs/kaghaz-mobile-demo.mp4` does not go into git; leave the local file untouched.
- Owner rule (2026-12-11): run only **one agent at a time** (`team up <one agent>`).
- Local branch `codex/document-workflows` (main checkout, commit 48780b5 + uncommitted README/docker-compose/.env.example edits + `web/docs/kaghaz-mobile-demo.mp4`) holds owner/Codex work that overlaps #20/#24/#25 and adds gas/rent/bank flows. **Do not delete or switch away from it destructively**; the orchestrator works in `.claude/worktrees/lead`. Owner decision (2026-12-11): port it via agent tasks #32–#37 (it is the unreviewed reference; pushed to origin as a backup). Compose hardening, `.gitignore` and `.env.example` landed by the orchestrator.
- Next up: verify the app with configured Paperless, Anthropic and Discord; M1 baseline on ≥50 consented, redacted bills. `PLAN.md` still says Telegram (docs fix).
- Decisions: Paperless-ngx unmodified + companion service (not a fork); vision-LLM extraction; v1 "wrong charge" = consistency checks with evidence; Discord webhook reminders first (owner decision, replaces Telegram); electricity bills first.
- Owner to provide: real bills for the eval set (with consent), API key in `.env`, Discord webhook URL (server settings -> Integrations -> Webhooks).
