# Evals

```
.venv/bin/python -m evals.run --stub     # check the harness
```

The stub is not an accuracy measurement. `--live` is reserved. The 10 bills in `data/` are
synthetic (`python -m evals.make_synthetic`), so no number from them says how well real bills
are read.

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

## Metrics

- **Per field:** exact match after normalizing by type (date, month, money, quantity, id, text).
  A correct "not on the bill" counts as correct; the `printed` column shows how many documents
  had a value.
- **Strict documents:** all key fields right (`KEY_FIELDS` in `score.py`), and all fields right.
- A document with no prediction at all scores zero on every field.
- Findings precision is not measured yet: there are no checks to score.
