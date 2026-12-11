# Evals

```
.venv/bin/python -m evals.run --stub              # check the harness, no key needed
.venv/bin/python -m evals.run --live              # real extraction on every labelled bill
.venv/bin/python -m evals.run --live --refresh    # ignore cached results
```

Each run covers one document type, `--document-type` (default `electricity_bill`):

| type | folder |
|---|---|
| `electricity_bill` | `data/` |
| `gas_bill` | `gas_data/` |
| `rent_agreement` | `rent_data/` |
| `bank_statement` | `bank_data/` |

**No accuracy number is published unless a report from this runner produced it** (with its
dataset size, model and commit). The stub is not a measurement, and scores on the synthetic
documents in these folders (`python -m evals.make_synthetic`) are not accuracy results: they say nothing
about how well real bills are read.

## Live runs

- Each bill goes through `extract_document`. OCR text is empty unless `<id>.ocr.txt` exists in
  `evals/raw/` (never in a dataset folder: the dataset check refuses stray files).
- Results are cached in `evals/.cache/` (gitignored: it holds quotes from the bills), keyed by
  the image hash, the model, the extraction prompt and the OCR text. A rerun with an unchanged
  setup makes no LLM call; CI never runs `--live` and needs no key.
- The model is `--model`, else `KAGHAZ_MODEL`, else the project default, and is named in the
  report. A key comes from `ANTHROPIC_API_KEY` or `.env`; without one, `--live` exits with
  code 2 unless every bill is already cached.
- Dataset check first: `--live` refuses to send any image that is not synthetic or redacted.
- A bill whose extraction fails (LLM or render error) scores zero on every field and is listed
  by id and error class; one where no field could be read is listed as `nothing read`.
  Failures are not cached.
- The report adds the checks: per check code, how many documents were `ok`, `flagged` or
  `unsure`. A `flagged` finding on a bill whose **labelled** charges add up is listed as a
  false alarm (id and code only), for electricity and gas bills; it is not measured for rent
  agreements or bank statements. That test uses the label only, so a `units_match` flag on a
  bill with a genuinely inconsistent reading would also show up there: look at the bill.
- The report holds ids, field names, codes and counts, never values, quotes or text.

## Adding a real bill

The steps are the same for every type; use that type's folder instead of `evals/data/`. On a
rent agreement, check the clauses for names, CNICs and addresses; on a bank statement, check
every transaction line.

Only with the owner of the bill's consent.

1. Put the original in `evals/raw/` (gitignored). Never anywhere else in the repo.
2. Pick an id that says nothing about the person: `lesco-001`.
3. Write `evals/raw/lesco-001.boxes.json`, with pixel boxes around everything personal:

   ```json
   {
     "boxes": [
       {"x": 40, "y": 120, "w": 300, "h": 40, "category": "name"},
       {"x": 40, "y": 165, "w": 420, "h": 80, "category": "address"}
     ],
     "not_present": ["cnic"]
   }
   ```

   Every category must be boxed or listed in `not_present`: `cnic`, `name`, `address`,
   `account_number` (consumer number/ID), `reference_number`, `meter_number`, `phone`,
   `barcode` (barcodes and QR codes). A category can have several boxes: bills repeat these
   on the payment stub.

4. Redact:

   ```
   .venv/bin/python -m evals.redact evals/raw/lesco-001.jpg \
       --manifest evals/raw/lesco-001.boxes.json --out evals/data/lesco-001.png
   ```

   This writes the PNG and `lesco-001.redaction.json` (boxes and the image hash). A PDF has to
   be exported to an image first, into `evals/raw/`.

5. **Open the PNG and look at all of it**, including the stub, margins, handwriting and stamps.
   The tool only covers the boxes you gave it.
6. Label it in `evals/data/lesco-001.json`, reading the **redacted** image.
7. Run `.venv/bin/python -m pytest tests/evals -q`, then commit only the PNG, the label and the
   redaction record.

## Label format

Schema: `label_schema.json` (regenerate with `python -m evals.labels`).

```json
{
  "id": "lesco-001",
  "doc_type": "electricity_bill",
  "synthetic": false,
  "image": "lesco-001.png",
  "fields": { "due_date": "2026-03-24", "fpa": "-120.50", "...": null }
}
```

- `doc_type` is one of the four types above, and `fields` has every field of that type's schema.
- `null` means not readable on the image. A charge line the document does not have is `null`
  **and** listed in `"not_printed": ["meter_rent"]`. Allowed there: `fpa`, `gst`,
  `electricity_duty`, `tv_fee`, `meter_rent`, `arrears` (electricity) and `fixed_charges`,
  `gst`, `meter_rent`, `arrears`, `late_payment_surcharge` (gas).
- Bank balances: `-` or `DR` is overdrawn. Totals have no sign.
- Values are strings, never JSON numbers. Preferred: `YYYY-MM-DD`, `YYYY-MM` for the billing
  month, plain decimals for money with `-` for a credit.
- On a real document `reference_number`, `consumer_number`, `landlord` and `tenant` are always
  `null`: they are redacted.

## Metrics

- **Per field:** exact match after normalizing by type (date, month, money, quantity, id, text).
  A correct "not on the bill" counts as correct; the `printed` column shows how many documents
  had a value.
- **Not printed vs unreadable:** for a listed line, only "not printed" is correct. Claiming "not
  printed" for any other field is an error of its own (`marked_not_printed`), because the checks
  count such a charge as zero.
- **Strict documents:** all key fields right (`KEY_FIELDS_BY_TYPE` in `score.py`), and all fields
  right. Bank debit rows are not labelled or scored.
- A document with no prediction at all scores zero on every field.
- Findings precision is not measured yet: there are no checks to score.
