---
type: state
owner: orchestrator
updated: 2026-12-09
---
# Project state

- Phase: **M0 skeleton** (see PLAN.md §4).
- Done: repo + team workflow + plan; #1 extract schema + LLM wrapper (PR #5); #2 api skeleton + Paperless client (PR #6). 104 tests green.
- In flight: #3 evals, #4 web.
- Next up: PDF page rendering for the vision model (follow-up from #5/#6); wire upload → extract.
- Decisions: Paperless-ngx unmodified + companion service (not a fork); vision-LLM extraction; v1 "wrong charge" = consistency checks with evidence; Telegram reminders first; electricity bills first.
- Owner to provide: real bills for the eval set (with consent), API key in `.env`, Telegram bot token.
