---
type: module
owner: web
updated: 2026-12-09
---
# Module: web

## Code map
- `web/src/app/page.tsx`: upload page; `documents/[id]/page.tsx`: `sample` → demo bill, digits → real document.
- `web/src/app/api/documents/`: Next routes that forward to the API.
- `web/src/lib/api.ts`: the only browser API client (types, errors). `proxy.ts`: server side, adds the token.
- `web/src/lib/bill.ts`: bill/finding types, money and date formatting. `explain.ts` generates Urdu paragraphs from evidenced bill fields and check results. `sample.ts` + `public/sample-bill.svg`: invented demo bill.
- `web/src/components/`: `Upload`; `DocumentStatus` (polls) → `DocumentView` (pure: status, failure messages, skipped-pages warning, `BillFields`, `Findings` if any); `SampleDocument` (`BillFields`, `UrduPanel`, `Findings`).
- `web/src/lib/api.ts` `readFields`: normalises `fields` once, so a missing or malformed entry shows "not returned by the server".
- Tests sit beside the code (`*.test.ts[x]`). Screenshots: `web/docs/`.

## Public interfaces
- Browser: `POST /api/documents`, `GET /api/documents/{id}` mirror the HTTP contract in `kb/modules/api.md`; the proxy adds 403 (cross-site) and 503 `{"code":"api_unreachable"}`.
- Env (`web/.env.local`, see `web/.env.example`): `NEXT_PUBLIC_API_URL`, `KAGHAZ_API_TOKEN` (server only).

## Verify
- `cd web && npm run lint && npm test && npm run build`

## Gotchas
- The UI has no login, so `dev` and `start` bind to 127.0.0.1: anyone who can reach the port can use the API token. Opening it to a phone on the LAN needs auth first.
- A real document shows extracted fields with evidence, findings, an Urdu explanation, and a warning when some pages were skipped.
- Noto Nastaliq Urdu ships with the web dependencies and is served with the app.
- Money stays a decimal string; never `Number()` it.
