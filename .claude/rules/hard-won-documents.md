---
paths:
  - "kaghaz/**"
  - "evals/**"
---

# Hard-won knowledge: documents (from planning research, 2026-12-09)

- **OCR:** Tesseract is weak on Urdu Nastaliq (worst system in the 2025 Urdu newspaper OCR benchmark). Pakistani bills are mostly printed English with some Urdu. Plan: Paperless-ngx OCR (Tesseract `eng`) gives searchable text; field extraction reads the **page image with a vision LLM** plus the OCR text. Benchmarks on invoices show direct multimodal extraction generally beats text-only parsing.
- **Bill fields that matter:** due date, amount payable within due date, amount after due date (includes the late payment surcharge), billing month, units, reference/consumer number, previous arrears, FPA/FCA (fuel price adjustment, the same monthly charge under several names), GST, electricity duty, TV fee, meter rent.
- **Late fees differ by company and change over time** (K-Electric publishes 5% then 10%; other DISCOs ~10% after due date; grace periods 3 vs 7 days in different sources). Never hard-code a surcharge rate as truth: read the printed after-due amount from the bill, and treat our own computed rate as a consistency check only.
- **Overcharge detection, v1 = consistency, not tariff law:** components must sum to the total; after-due minus within-due must be a plausible surcharge; units must equal present minus previous reading; sudden jumps vs the user's previous bills are flagged; a detected arrear is explained. Each finding carries the evidence (fields + arithmetic) and a confidence. Tariff-slab verification is a later phase with a versioned tariff table and its source.
- **Paperless-ngx is GPL-3.0** (Django + DRF + Celery/Redis, Angular UI). We run it **unmodified as a service** and integrate through its REST API (the same pattern as paperless-gpt / paperless-ai). A fork is only for a change the API cannot do, and any fork stays GPL-3.0.
- **Evals:** score field-level exact match per field type (date, money, id, text) and a strict per-document score (all key fields right). Report both with the dataset size. No accuracy claim in README without the eval report that produced it.
