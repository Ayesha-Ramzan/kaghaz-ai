---
paths:
  - "web/**"
---

# Web frontend conventions

- Next.js (App Router, TypeScript, Tailwind). Dev server `npm run dev` on :3000 talking to the API on :8000.
- Urdu text is RTL: wrap it in `dir="rtl" lang="ur"` and use a Nastaliq-capable font (Noto Nastaliq Urdu) with generous line-height. Numbers and dates inside Urdu stay readable (Western digits, explicit PKR).
- Mobile first: most users open this on a phone. Check 360 px width.
- Never render raw document images from a public URL; they come through the authenticated API.
