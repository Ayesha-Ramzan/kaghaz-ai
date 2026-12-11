"""Generate the synthetic documents of every type. All values are invented.

    python -m evals.make_synthetic
"""

import json
import random
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from evals.labels import DATA_DIR, DATA_DIRS, FIELD_NAMES, NOT_PRINTABLE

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
    printed: dict, captions: dict = PRINTED_NAMES, title_text: str = "ELECTRICITY BILL"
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


def _write(out_dir: Path, doc_id: str, doc_type: str, fields: dict, image: Image.Image) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    image.save(out_dir / f"{doc_id}.png", "PNG", optimize=True)
    label = {
        "id": doc_id,
        "doc_type": doc_type,
        "synthetic": True,
        "image": f"{doc_id}.png",
        "fields": fields,
    }
    # These generators leave a charge null only when they do not draw its line.
    absent = [
        name
        for name, value in fields.items()
        if value is None and name in NOT_PRINTABLE.get(doc_type, ())
    ]
    if absent:
        label["not_printed"] = absent
    (out_dir / f"{doc_id}.json").write_text(json.dumps(label, indent=2) + "\n", encoding="utf-8")


def generate(out_dir: Path = DATA_DIR, count: int = 10) -> None:
    for index in range(count):
        printed, fields = _bill(index)
        doc_id = f"synthetic-{index + 1:03d}"
        _write(out_dir, doc_id, "electricity_bill", fields, _draw(printed))


GAS_CAPTIONS = {
    "consumer_number": "CONSUMER NO",
    "billing_month": "BILL MONTH",
    "issue_date": "ISSUE DATE",
    "due_date": "DUE DATE",
    "previous_reading": "PREVIOUS READING",
    "present_reading": "PRESENT READING",
    "energy_mmbtu": "CONSUMPTION (MMBTU)",
    "gross_calorific_value": "GCV",
    "gas_charges": "GAS CHARGES",
    "fixed_charges": "FIXED CHARGES",
    "gst": "GST",
    "meter_rent": "METER RENT",
    "arrears": "ARREARS",
    "late_payment_surcharge": "LATE PAYMENT SURCHARGE",
    "amount_within_due_date": "PAYABLE WITHIN DUE DATE",
    "amount_after_due_date": "PAYABLE AFTER DUE DATE",
}


def generate_gas(out_dir: Path = DATA_DIRS["gas_bill"]) -> None:
    for index, company in enumerate(("SNGPL", "SSGC"), start=1):
        charges = {
            "gas_charges": Decimal("180.20") * index,
            "fixed_charges": Decimal("600.00"),
            "gst": Decimal("167.50"),
            # The second bill has neither line.
            "meter_rent": Decimal("40.00") if index == 1 else None,
            "arrears": Decimal("250.00") if index == 1 else None,
        }
        within = sum((v for v in charges.values() if v is not None), Decimal(0))
        surcharge = _money(within * Decimal("0.10"))
        charges |= {
            "late_payment_surcharge": surcharge,
            "amount_within_due_date": within,
            "amount_after_due_date": within + surcharge,
        }
        values = {
            "company": company,
            "consumer_number": f"TEST-GAS-{index:06d}",
            "billing_month": "2026-11",
            "issue_date": "2026-11-10",
            "due_date": "2026-11-25",
            "previous_reading": "2000",
            "present_reading": str(2000 + 15 * index),
            "energy_mmbtu": str(Decimal("0.54") * index),
            "gross_calorific_value": "1014",
            **{name: None if v is None else str(v) for name, v in charges.items()},
        }
        fields = {name: values[name] for name in ("company", *GAS_CAPTIONS)}
        image = _draw(fields, GAS_CAPTIONS, "GAS BILL")
        _write(out_dir, f"synthetic-gas-{index:03d}", "gas_bill", fields, image)


def _page(title: str, lines: list[str]) -> Image.Image:
    image = Image.new("RGB", (900, 900), "white")
    draw = ImageDraw.Draw(image)
    draw.text((40, 30), title, font=ImageFont.load_default(size=36), fill="black")
    body = ImageFont.load_default(size=24)
    draw.text((40, 85), "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT", font=body, fill=(180, 0, 0))
    for number, line in enumerate(lines):
        draw.text((40, 160 + number * 48), line, font=body, fill="black")
    return image


def generate_rent(out_dir: Path = DATA_DIRS["rent_agreement"]) -> None:
    fields = {
        "landlord": "Example Owner",
        "tenant": "Example Tenant",
        "rent_amount": "27000.00",
        "rent_payment_day": "5",
        "start_date": "2027-01-01",
        "end_date": "2027-12-31",
        "deposit": "54000.00",
        "increase_clause": "No increase during this term.",
        "notice_clause": "Either side gives thirty days notice.",
        "renewal_clause": "Renewal must be in writing.",
    }
    captions = {
        "landlord": "Landlord",
        "tenant": "Tenant",
        "rent_amount": "Monthly rent (PKR)",
        "rent_payment_day": "Rent due each month on day",
        "start_date": "Start date",
        "end_date": "End date",
        "deposit": "Security deposit (PKR)",
        "increase_clause": "Increase",
        "notice_clause": "Notice",
        "renewal_clause": "Renewal",
    }
    image = _page("RENT AGREEMENT", [f"{captions[n]}: {v}" for n, v in fields.items()])
    _write(out_dir, "synthetic-rent-001", "rent_agreement", fields, image)


def generate_bank(out_dir: Path = DATA_DIRS["bank_statement"]) -> None:
    fields = {
        "bank_name": "Example Bank",
        "start_date": "2027-01-01",
        "end_date": "2027-02-28",
        "opening_balance": "1000.00",
        "closing_balance": "1274.50",
        "total_debits": "225.50",
        "total_credits": "500.00",
        "total_fees": "25.50",
    }
    lines = [f"{name.replace('_', ' ').title()}: {value}" for name, value in fields.items()]
    lines += [
        "Currency: PKR",
        "02/01/2027  Example deposit        Credit 500.00",
        "03/01/2027  Example subscription   Debit 100.00",
        "03/02/2027  Example subscription   Debit 100.00",
        "04/02/2027  Card fee               Debit 25.50",
    ]
    image = _page("BANK STATEMENT", lines)
    _write(out_dir, "synthetic-bank-001", "bank_statement", fields, image)


if __name__ == "__main__":
    generate()
    generate_gas()
    generate_rent()
    generate_bank()
