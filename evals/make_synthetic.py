"""Generate the 10 synthetic bills in evals/data/. All values are invented.

    python -m evals.make_synthetic
"""

import json
import random
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from evals.labels import DATA_DIR, FIELD_NAMES

COMPANIES = ("LESCO", "K-Electric", "IESCO", "FESCO", "MEPCO")
DATE_STYLES = ("%d %b %y", "%d/%m/%Y", "%d-%b-%Y", "%d.%m.%Y", "%d %B %Y")
PRINTED_NAMES = {
    "reference_number": "REFERENCE NO",
    "consumer_number": "CONSUMER ID",
    "billing_month": "BILL MONTH",
    "issue_date": "ISSUE DATE",
    "due_date": "DUE DATE",
    "units": "UNITS CONSUMED",
    "previous_reading": "PREVIOUS READING",
    "present_reading": "PRESENT READING",
    "energy_charges": "COST OF ELECTRICITY",
    "fpa": "FUEL PRICE ADJUSTMENT",
    "gst": "GST",
    "electricity_duty": "ELECTRICITY DUTY",
    "tv_fee": "TV FEE",
    "meter_rent": "METER RENT",
    "arrears": "ARREARS",
    "amount_within_due_date": "PAYABLE WITHIN DUE DATE",
    "amount_after_due_date": "PAYABLE AFTER DUE DATE",
}


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _bill(index: int) -> tuple[dict, dict]:
    """Return (printed text per field, canonical label per field)."""
    rng = random.Random(index)
    month = date(2026, index + 1, 1)
    issued = month + timedelta(days=rng.randint(7, 11))
    due = issued + timedelta(days=15)
    units = rng.randint(80, 650)
    previous = rng.randint(1000, 90000)
    energy = _money(units * Decimal(rng.randint(2200, 3800)) / 100)
    charges = {
        "energy_charges": energy,
        # Every third bill has a fuel credit, printed with CR.
        "fpa": _money(units * Decimal(rng.randint(50, 350)) / 100) * (-1 if index % 3 == 2 else 1),
        "gst": _money(energy * Decimal("0.18")),
        "electricity_duty": _money(energy * Decimal("0.015")),
        "tv_fee": Decimal("35.00"),
        "meter_rent": Decimal("25.00") if index % 2 == 0 else None,
        "arrears": _money(Decimal(rng.randint(50000, 400000)) / 100) if index % 4 == 1 else None,
    }
    total = sum((v for v in charges.values() if v is not None), Decimal(0))
    charges["amount_within_due_date"] = total
    charges["amount_after_due_date"] = _money(total * Decimal("1.10"))

    style = DATE_STYLES[index % len(DATE_STYLES)]
    company = COMPANIES[index % len(COMPANIES)]
    reference = f"00 00000 {index:07d}" if index % 5 != 1 else None
    consumer = f"TEST-{index:06d}" if index % 5 != 0 else None
    values = {
        "company": (company, company),
        "reference_number": (reference, reference),
        "consumer_number": (consumer, consumer),
        "billing_month": (month.strftime("%b %y").upper(), month.strftime("%Y-%m")),
        "issue_date": (issued.strftime(style).upper(), issued.isoformat()),
        "due_date": (due.strftime(style).upper(), due.isoformat()),
        "units": (str(units), str(units)),
        "previous_reading": (str(previous), str(previous)),
        "present_reading": (str(previous + units), str(previous + units)),
    }
    for name, amount in charges.items():
        if amount is None:
            values[name] = (None, None)
            continue
        printed = f"{abs(amount):,.2f}" + (" CR" if amount < 0 else "")
        if name.startswith("amount_"):
            printed = f"Rs. {printed}"
        values[name] = (printed, str(amount))
    return (
        {name: values[name][0] for name in FIELD_NAMES},
        {name: values[name][1] for name in FIELD_NAMES},
    )


def _draw(printed: dict) -> Image.Image:
    image = Image.new("RGB", (900, 1200), "white")
    draw = ImageDraw.Draw(image)
    title = ImageFont.load_default(size=36)
    body = ImageFont.load_default(size=24)
    draw.text((40, 30), f"{printed['company']} - ELECTRICITY BILL", font=title, fill="black")
    draw.text((40, 85), "SYNTHETIC SAMPLE - NOT A REAL BILL", font=body, fill=(180, 0, 0))
    y = 160
    for name, caption in PRINTED_NAMES.items():
        if printed[name] is None:
            continue
        draw.text((40, y), caption, font=body, fill="black")
        draw.text((520, y), printed[name], font=body, fill="black")
        draw.line((40, y + 38, 860, y + 38), fill=(200, 200, 200))
        y += 52
    return image


def generate(out_dir: Path = DATA_DIR, count: int = 10) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for index in range(count):
        doc_id = f"synthetic-{index + 1:03d}"
        printed, fields = _bill(index)
        _draw(printed).save(out_dir / f"{doc_id}.png", "PNG", optimize=True)
        label = {
            "id": doc_id,
            "doc_type": "electricity_bill",
            "synthetic": True,
            "image": f"{doc_id}.png",
            "fields": fields,
        }
        (out_dir / f"{doc_id}.json").write_text(
            json.dumps(label, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    generate()
