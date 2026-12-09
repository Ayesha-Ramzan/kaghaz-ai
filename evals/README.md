# Evals

```
.venv/bin/python -m evals.run --stub              # check the harness, no key needed
.venv/bin/python -m evals.run --live              # real extraction on every labelled bill
.venv/bin/python -m evals.run --live --refresh    # ignore cached results
.venv/bin/python -m evals.run --stub --document-type gas_bill
.venv/bin/python -m evals.run --stub --document-type rent_agreement
.venv/bin/python -m evals.run --stub --document-type bank_statement
```

The runner reports one document type at a time. To run on a labelled real dataset, select
the type with `--document-type` and pass the dataset folder with `--data`. Each report
identifies the number of synthetic and real documents it used.

**No accuracy number is published unless a report from this runner produced it** (with its
dataset size, model and commit). The stub is not a measurement, and scores on the synthetic
bills in `data/` (`python -m evals.make_synthetic`) are not accuracy results: they say nothing
about how well real bills are read.

## Live runs

- Each bill goes through `extract_document`. Real eval bills send only their redacted images.
  Synthetic bills can use a `<id>.ocr.txt` sidecar in `evals/raw/`.
- Results are cached in `evals/.cache/` (gitignored: it holds quotes from the bills), keyed by
  the image hash, the model, the extraction prompt and the OCR text. A rerun with an unchanged
  setup makes no LLM call; CI never runs `--live` and needs no key.
- The model is `--model`, else `KAGHAZ_MODEL`, else the project default, and is named in the
  report. A key comes from `ANTHROPIC_API_KEY` or `.env`; without one, `--live` exits with
  code 2 unless every bill is already cached.
- Dataset check first: `--live` refuses to send any image that is not synthetic or redacted.
- A bill whose extraction fails (LLM or render error) scores zero on every field and is listed
  by id and error class; failures are not cached.
- The report counts `ok`, `flagged` and `unsure` results by check code. It lists a flagged
  charge total as a false alarm when the labelled charges add up. A real bill with any
  unlabelled charge is excluded from that comparison.
- The report holds ids, field names, codes and counts, never values, quotes or text.

## Adding a real bill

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

- `fields` has every `ElectricityBill` field. `null` means it is not readable on the image.
- Values are strings, never JSON numbers. Preferred: `YYYY-MM-DD`, `YYYY-MM` for the billing
  month, plain decimals for money with `-` for a credit.
- On a real bill `reference_number` and `consumer_number` are always `null`: they are redacted.
- On a real agreement, redact both parties and set the `landlord` and `tenant` fields to
  `null`. Review rent clauses and bank transactions for personal identifiers before adding
  any real document to the dataset.

## Metrics

- **Per field:** exact match after normalizing by type (date, month, money, quantity, id, text).
  A correct "not on the bill" counts as correct; the `printed` column shows how many documents
  had a value.
- **Strict documents:** all key fields right (`KEY_FIELDS` in `score.py`), and all fields right.
- A document with no prediction at all scores zero on every field.
- Findings precision needs labelled outcomes for each check. The charge-total false-alarm
  count is a separate diagnostic.
