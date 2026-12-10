---
type: module
owner: web
updated: 2026-12-11
---
# Module: web

## Code map
- `web/src/app/page.tsx`: upload page; `documents/[id]/page.tsx`: `sample` → demo bill, digits → real document.
- `web/src/app/api/documents/`: Next routes that forward to the API.
- `web/src/lib/api.ts`: the only browser API client (types, errors). `proxy.ts`: server side, adds the token.
- `web/src/lib/bill.ts`: bill/finding types, money and date formatting. `sample.ts` + `public/sample-bill.svg`: invented demo bill.
- `web/src/components/`: `Upload`; `DocumentStatus` (polls) → `DocumentView` (pure: status, failure messages, skipped-pages warning, `BillFields`, `Findings` if any); `SampleDocument` (`BillFields`, `UrduPanel`, `Findings`).
- `web/src/lib/api.ts` `readFields` / `readFinding`: normalise once. A missing or malformed field shows "not returned by the server"; a finding with any unknown or malformed part is dropped.
- `web/src/components/Findings.tsx`: flagged (problem, warning, info), then unsure, then ok; renders only from the finding's own evidence.
- Tests sit beside the code (`*.test.ts[x]`). Screenshots: `web/docs/`.

## Public interfaces
- Browser: `POST /api/documents`, `GET /api/documents/{id}` mirror the HTTP contract in `kb/modules/api.md`; the proxy adds 403 (cross-site) and 503 `{"code":"api_unreachable"}`.
- Env (`web/.env.local`, see `web/.env.example`): `NEXT_PUBLIC_API_URL`, `KAGHAZ_API_TOKEN` (server only).

## Verify
- `cd web && npm run lint && npm test && npm run build`

## Gotchas
- The UI has no login, so `dev` and `start` bind to 127.0.0.1: anyone who can reach the port can use the API token. Opening it to a phone on the LAN needs auth first.
- A real document shows the API's fields with evidence, the skipped-pages warning and failures. The API serves no page image or Urdu explanation yet, so neither is shown; never fill them from sample data.
- `Finding` mirrors `kaghaz/checks/findings.py`. A new status, severity or field name there makes the UI drop that finding until `api.ts` knows it.
- The build downloads Noto Nastaliq Urdu from Google Fonts, so it needs network.
- Money stays a decimal string; never `Number()` it.
