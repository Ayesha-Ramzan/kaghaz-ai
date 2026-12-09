# Engineering Bar (all modules)

- A task is done only when its acceptance criteria pass with automated tests. Compiling is not evidence.
- New behavior → new tests. Bug fix → regression test first. Never delete or weaken a test to get green.
- Follow `CLAUDE.md` "Hard-won knowledge" exactly; if a rule there seems wrong, stop and report — do not silently deviate.
- Privacy is not advisory: user documents contain CNIC numbers, names, addresses and account numbers. Never log document text or images, never commit a real document, never send a document to a third-party API that is not configured by the owner. Eval data is redacted before it enters the repo.
- Money is `Decimal` (or integer paisa), never float. A check that cannot decide says "unsure", never "ok".
- No secrets in code or logs.
- Prefer the smallest correct change. No speculative abstractions, no unrelated refactors in a task PR.
- Comments explain *why*, especially a platform quirk; name the failure it prevents.
- New third-party dependency → justify it in the PR (maintenance, license, size, alternatives).
- Library/API usage: when unsure of a current API, look it up (context7 MCP or official docs) instead of guessing.
- Verify light, don't loop: run the specific tests you touched plus your module's Verify commands once, then report.
