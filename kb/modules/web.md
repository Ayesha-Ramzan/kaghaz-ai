---
type: module
owner: web
updated: 2026-12-11
---
# Module: web

## Code map
- `web/src/app/page.tsx`: upload page; `history/page.tsx`: paginated uploads; `documents/[id]/page.tsx`: `sample` → demo bill, digits → real document.
- `web/src/app/api/documents/`: Next routes that forward to the API.
- `web/src/lib/api.ts`: the only browser API client (types, errors). `proxy.ts`: server side, adds the token.
- `web/src/lib/bill.ts`: document types, per-type field lists (`TYPE_FIELDS`) and labels, finding types, money and date formatting.
- `web/src/lib/explain.ts`: Urdu + Roman Urdu summary from templates and evidenced values only. `sample.ts` + `public/sample-bill.svg`: invented demo bill.
- `web/src/lib/i18n.ts`: the three UI languages (`en`, `ur`, `ur-Latn`), the typed dictionaries and `t()`. `server-locale.ts` reads the `kaghaz_language` cookie for server components.
- `web/src/components/LanguageProvider.tsx` + `LanguageMenu.tsx`: client context, cookie persistence, `html` lang/dir and the header globe dialog.
- `web/src/components/`: `SiteHeader` (active navigation + language menu), `Upload` (type cards), `HistoryList` (Latest + one section per document type, with status, privacy-limited summary, and per-section Load more), `DocumentStatus` (polls), and `DocumentView` (summary, evidence and findings). `SampleDocument` reuses the summary and detail cards.
- `web/src/lib/api.ts` `readDocument`: normalises once, per document type. A missing or malformed field shows "not returned by the server"; a finding with any unknown or malformed part is dropped and counted in `dropped_findings`.
- `web/src/components/Findings.tsx`: flagged (problem, warning, info), then unsure, then ok; renders only from the finding's own evidence.
- Tests sit beside the code (`*.test.ts[x]`). Screenshots: `web/docs/`.

## Public interfaces
- Browser: `GET /api/documents`, `POST /api/documents`, `GET /api/documents/{id}` and `POST /api/documents/{id}/questions` mirror the HTTP contract in `kb/modules/api.md`. History forwards the cursor as `before_id`, fetches the Latest strip with `limit=2`, and fetches each type section with `type` + `limit=5`; it uses only the summary from the list endpoint.
- Env (`web/.env.local`, see `web/.env.example`): `NEXT_PUBLIC_API_URL`, `KAGHAZ_API_TOKEN` (server only).

## Verify
- `cd web && npm run lint && npm test && npm run build`

## Gotchas
- The UI has no login, so `dev` and `start` bind to 127.0.0.1: anyone who can reach the port can use the API token. Opening it to a phone on the LAN needs auth first.
- A real document shows the API's fields with evidence, the skipped-pages warning and failures. The API serves no page image, so none is shown; never fill anything from sample data.
- `Finding` mirrors `kaghaz/checks/findings.py`. A new status, severity or field name there makes the UI drop that finding until `api.ts` knows it.
- A new schema field must be added to `TYPE_FIELDS` and `FIELD_LABELS`, or it is not shown.
- Component interaction tests opt into jsdom with `// @vitest-environment jsdom`.
- History loads the Latest strip plus four type sections in parallel (five `GET /documents` calls). Empty sections are hidden; a section with older rows shows a loaded-count plus `+`. One failed section shows its own error card; if every call fails there is one retry card.
- The Urdu font is packaged with the app and served locally.
- Money stays a decimal string; never `Number()` it.
- UI text goes through `t(locale, key)` on the server and `useTranslate()` in client components. Add a key to `en`, `ur` and `ur-Latn` in `i18n.ts`; the `Record<MessageKey, string>` types make a missing translation a compile error. `FIELD_LABELS`/`DOCUMENT_TYPES` in `bill.ts` are still the API/type keys, but labels are rendered with `fieldLabel`/`typeLabel`.
- The chosen language is the `kaghaz_language` cookie (`en` by default). `app/layout.tsx` reads it with `getLocale()`, so every route is dynamic. Switching calls `router.refresh()` so server components re-render; client components update immediately.
- Urdu sets `html dir="rtl"`. Dates, money and evidence quotes are wrapped in `<bdi dir="ltr">`/`dir="auto"` so numbers and English quotes stay readable in an RTL sentence.
- History stores error message keys, not translated strings, so switching language does not reload the list or leave an error in the old language.
