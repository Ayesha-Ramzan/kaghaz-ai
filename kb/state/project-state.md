---
type: state
owner: orchestrator
updated: 2026-12-09
---
# Project state

- Phase: **M0 skeleton** (see PLAN.md §4).
- Done: repo + team workflow + plan; #1 extract schema + LLM wrapper (PR #5); #2 api skeleton + Paperless client (PR #6); #3 evals: redaction tool, label format, 10 synthetic bills, stub eval runner, CI (PR #7); #4 web: Next.js upload + Urdu document page with sample/mock mode (PR #8); #10 extract: PDF rendering + extract_document (PR #12); #13 skipped pages surfaced (PR #14); #11 api extraction wired, fields + skipped_pages on GET (PR #16); #15 consistency checks (PR #18); #17 web real fields (PR #19); #21 api findings (PR #23); #22 evals live runner (PR #26).
- In flight: #20 extract (not-printed charges); #24 api (Discord reminders); #25 web (findings UI).
- Next up: API endpoints for extracted fields/findings (web needs them); PDF page rendering for the vision model (follow-up from #5/#6); wire upload → extract.
- Decisions: Paperless-ngx unmodified + companion service (not a fork); vision-LLM extraction; v1 "wrong charge" = consistency checks with evidence; Discord webhook reminders first (owner decision, replaces Telegram); electricity bills first.
- Owner to provide: real bills for the eval set (with consent), API key in `.env`, Discord webhook URL (server settings -> Integrations -> Webhooks).
