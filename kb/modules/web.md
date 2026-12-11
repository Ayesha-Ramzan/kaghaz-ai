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
- `web/src/lib/bill.ts`: document types, per-type field lists (`TYPE_FIELDS`) and labels, finding types, money and date formatting.
- `web/src/lib/explain.ts`: Urdu + Roman Urdu summary from templates and evidenced values only. `sample.ts` + `public/sample-bill.svg`: invented demo bill.
- `web/src/components/`: `Upload` (type select); `RentQuestions` (rent only); `DocumentStatus` (polls) → `DocumentView` (pure: status, failure messages, skipped-pages warning, `BillFields`, `UrduPanel`, `Findings` if any, hidden-checks line, rent questions); `SampleDocument` (`BillFields`, `UrduPanel`, `Findings`).
- `web/src/lib/api.ts` `readDocument`: normalises once, per document type. A missing or malformed field shows "not returned by the server"; a finding with any unknown or malformed part is dropped and counted in `dropped_findings`.
- `web/src/components/Findings.tsx`: flagged (problem, warning, info), then unsure, then ok; renders only from the finding's own evidence.
- Tests sit beside the code (`*.test.ts[x]`). Screenshots: `web/docs/`.

## Public interfaces
- Browser: `POST /api/documents`, `GET /api/documents/{id}`, `POST /api/documents/{id}/questions` mirror the HTTP contract in `kb/modules/api.md`; the proxy adds 403 (cross-site) and 503 `{"code":"api_unreachable"}`.
- Env (`web/.env.local`, see `web/.env.example`): `NEXT_PUBLIC_API_URL`, `KAGHAZ_API_TOKEN` (server only).

## Verify
- `cd web && npm run lint && npm test && npm run build`

## Gotchas
- The UI has no login, so `dev` and `start` bind to 127.0.0.1: anyone who can reach the port can use the API token. Opening it to a phone on the LAN needs auth first.
- A real document shows the API's fields with evidence, the skipped-pages warning and failures. The API serves no page image, so none is shown; never fill anything from sample data.
- `Finding` mirrors `kaghaz/checks/findings.py`. A new status, severity or field name there makes the UI drop that finding until `api.ts` knows it.
- A new schema field must be added to `TYPE_FIELDS` and `FIELD_LABELS`, or it is not shown.
- Component interaction tests opt into jsdom with `// @vitest-environment jsdom`.
- The build downloads Noto Nastaliq Urdu from Google Fonts, so it needs network.
- Money stays a decimal string; never `Number()` it.
