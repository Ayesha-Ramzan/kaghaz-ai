"""Generate the 10 synthetic bills in evals/data/. All values are invented.

    python -m evals.make_synthetic
"""

import json
import random
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from evals.labels import DATA_DIR, FIELD_NAMES, GAS_DATA_DIR, HOUSEHOLD_DATA_DIR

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


def _draw(
    printed: dict, *, title_text: str = "ELECTRICITY BILL", captions: dict = PRINTED_NAMES,
) -> Image.Image:
    image = Image.new("RGB", (900, 1200), "white")
    draw = ImageDraw.Draw(image)
    title = ImageFont.load_default(size=36)
    body = ImageFont.load_default(size=24)
    draw.text((40, 30), f"{printed['company']} - {title_text}", font=title, fill="black")
    draw.text((40, 85), "SYNTHETIC SAMPLE - NOT A REAL BILL", font=body, fill=(180, 0, 0))
    y = 160
    for name, caption in captions.items():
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


def generate_gas(out_dir: Path = GAS_DATA_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    captions = {
        name: PRINTED_NAMES[name] for name in (
            "consumer_number", "billing_month", "issue_date", "due_date", "previous_reading",
            "present_reading", "gst", "meter_rent", "arrears",
            "amount_within_due_date", "amount_after_due_date",
        )
    }
    captions.update(
        energy_mmbtu="CONSUMPTION (MMBTU)", gross_calorific_value="GCV",
        gas_charges="GAS CHARGES", fixed_charges="FIXED CHARGES",
        late_payment_surcharge="LATE PAYMENT SURCHARGE",
    )
    for index, company in enumerate(("SNGPL", "SSGC"), start=1):
        doc_id = f"synthetic-gas-{index:03d}"
        fields = {
            "company": company, "consumer_number": f"TEST-GAS-{index:03d}", "billing_month": "2026-11",
            "issue_date": "2026-11-10", "due_date": "2026-11-25", "previous_reading": "2000",
            "present_reading": str(2000 + 15 * index), "energy_mmbtu": str(Decimal("0.54") * index),
            "gross_calorific_value": "1014", "gas_charges": str(Decimal("180.20") * index),
            "fixed_charges": "600.00", "gst": "167.50", "meter_rent": "40.00", "arrears": "0.00",
        }
        within = sum(Decimal(fields[name]) for name in ("gas_charges", "fixed_charges", "gst", "meter_rent"))
        surcharge = _money(within * Decimal("0.1"))
        fields.update(
            amount_within_due_date=str(within), amount_after_due_date=str(within + surcharge),
            late_payment_surcharge=str(surcharge),
        )
        _draw(fields, title_text="GAS BILL", captions=captions).save(out_dir / f"{doc_id}.png", optimize=True)
        label = {"id": doc_id, "doc_type": "gas_bill", "synthetic": True, "image": f"{doc_id}.png", "fields": fields}
        (out_dir / f"{doc_id}.json").write_text(json.dumps(label, indent=2) + "\n", encoding="utf-8")


def generate_household(out_dir: Path = HOUSEHOLD_DATA_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    templates = {
        "rent_agreement": {
            "landlord": "Example Owner", "tenant": "Example Tenant", "rent_amount": "27000.00",
            "rent_payment_day": "5", "start_date": "2027-01-01", "end_date": "2027-12-31",
            "deposit": "54000", "increase_clause": "No increase during this term.",
            "notice_clause": "Give thirty days notice.", "renewal_clause": "Renewal must be in writing.",
        },
        "bank_statement": {
            "bank_name": "Example Bank", "start_date": "2027-01-01", "end_date": "2027-02-28",
            "opening_balance": "1000.00", "closing_balance": "1274.50",
            "total_debits": "225.50", "total_credits": "500.00", "total_fees": "25.50",
        },
    }
    for doc_type, fields in templates.items():
        doc_id = f"synthetic-{doc_type.replace('_', '-')}-001"
        image = Image.new("RGB", (900, 900), "white")
        draw = ImageDraw.Draw(image)
        title = ImageFont.load_default(size=34)
        body = ImageFont.load_default(size=24)
        draw.text((40, 30), doc_type.replace("_", " ").upper(), font=title, fill="black")
        draw.text((40, 85), "SYNTHETIC SAMPLE", font=body, fill=(180, 0, 0))
        for index, (name, value) in enumerate(fields.items()):
            caption = "Rent due each month on day" if name == "rent_payment_day" else name.replace("_", " ").title()
            draw.text((40, 145 + index * 50), f"{caption}: {value}", font=body, fill="black")
        if doc_type == "bank_statement":
            draw.text(
                (40, 575),
                "Currency PKR\n03/01/2027  Example subscription     Debit 100.00\n"
                "03/02/2027  Example subscription     Debit 100.00\n"
                "04/02/2027  Card fee                 Debit 25.50",
                font=body, fill="black", spacing=12,
            )
        image.save(out_dir / f"{doc_id}.png", optimize=True)
        label = {"id": doc_id, "doc_type": doc_type, "synthetic": True, "image": f"{doc_id}.png", "fields": fields}
        (out_dir / f"{doc_id}.json").write_text(json.dumps(label, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    generate()
    generate_gas()
    generate_household()
