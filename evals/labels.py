"""Ground truth format, and the rules a dataset folder must satisfy to be committed."""

import hashlib
import json
from pathlib import Path
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    create_model,
    model_validator,
    TypeAdapter,
)

from kaghaz.schemas.electricity import ElectricityBill
from kaghaz.schemas.gas import GasBill
from kaghaz.schemas.household import BankStatement, RentAgreement
from kaghaz.schemas.parsing import parse_date, parse_money, parse_month, parse_quantity

DATA_DIR = Path(__file__).parent / "data"
GAS_DATA_DIR = Path(__file__).parent / "gas_data"
HOUSEHOLD_DATA_DIR = Path(__file__).parent / "household_data"
SCHEMA_PATH = Path(__file__).parent / "label_schema.json"

FIELD_NAMES = tuple(ElectricityBill.model_fields)

_MONEY = ["energy_charges", "fpa", "gst", "electricity_duty", "tv_fee", "meter_rent", "arrears", "amount_within_due_date", "amount_after_due_date"]
FIELD_TYPES = {
    "company": "text",
    "reference_number": "id",
    "consumer_number": "id",
    "billing_month": "month",
    "issue_date": "date",
    "due_date": "date",
    "units": "quantity",
    "previous_reading": "quantity",
    "present_reading": "quantity",
    **dict.fromkeys(_MONEY, "money"),
}
GAS_FIELD_TYPES = {
    name: FIELD_TYPES.get(name, "money") for name in GasBill.model_fields
}
GAS_FIELD_TYPES.update(energy_mmbtu="quantity", gross_calorific_value="quantity")
RENT_FIELD_TYPES = dict.fromkeys(RentAgreement.model_fields, "text")
RENT_FIELD_TYPES.update(rent_amount="money", deposit="money", rent_payment_day="quantity", start_date="date", end_date="date")
BANK_FIELD_TYPES = dict.fromkeys(BankStatement.model_fields, "money")
BANK_FIELD_TYPES.update(bank_name="text", start_date="date", end_date="date")
TYPES_BY_DOCUMENT = {
    "electricity_bill": FIELD_TYPES, "gas_bill": GAS_FIELD_TYPES,
    "rent_agreement": RENT_FIELD_TYPES, "bank_statement": BANK_FIELD_TYPES,
}
DATA_BY_DOCUMENT = {
    "electricity_bill": DATA_DIR, "gas_bill": GAS_DATA_DIR,
    "rent_agreement": HOUSEHOLD_DATA_DIR, "bank_statement": HOUSEHOLD_DATA_DIR,
}
PARSERS = {
    "date": parse_date,
    "month": parse_month,
    "money": parse_money,
    "quantity": parse_quantity,
}
# Redacted on every real bill, so there is nothing left on the image to label.
PERSONAL_FIELDS = ("reference_number", "consumer_number", "landlord", "tenant")

# Strings only: a JSON number would become a float, and money is never a float.
def label_fields(name: str, field_types: dict[str, str]) -> type[BaseModel]:
    return create_model(
        name, __config__=ConfigDict(extra="forbid", hide_input_in_errors=True),
        **{field: (str | None, ...) for field in field_types},
    )


LabelFields = label_fields("LabelFields", FIELD_TYPES)
GasLabelFields = label_fields("GasLabelFields", GAS_FIELD_TYPES)
RentLabelFields = label_fields("RentLabelFields", RENT_FIELD_TYPES)
BankLabelFields = label_fields("BankLabelFields", BANK_FIELD_TYPES)


class BaseLabel(BaseModel):
    """One document's ground truth. null means "not readable on the image"."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    synthetic: bool
    image: str

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.image != f"{self.id}.png":
            raise ValueError("image must be <id>.png")
        for name, kind in TYPES_BY_DOCUMENT[self.doc_type].items():
            value = getattr(self.fields, name)
            if value is None:
                continue
            if not value.strip():
                raise ValueError(f"{name}: use null, not an empty string")
            parser = PARSERS.get(kind)
            if parser:
                try:
                    parser(value)
                except ValueError:
                    raise ValueError(f"{name}: not a valid {kind}") from None
            if not self.synthetic and name in PERSONAL_FIELDS:
                raise ValueError(f"{name}: must be null on a real bill (it is redacted)")
        return self


class Label(BaseLabel):
    doc_type: Literal["electricity_bill"]
    fields: LabelFields


class GasLabel(BaseLabel):
    doc_type: Literal["gas_bill"]
    fields: GasLabelFields


class RentLabel(BaseLabel):
    doc_type: Literal["rent_agreement"]
    fields: RentLabelFields


class BankLabel(BaseLabel):
    doc_type: Literal["bank_statement"]
    fields: BankLabelFields


DatasetLabel = Label | GasLabel | RentLabel | BankLabel
LABEL_ADAPTER = TypeAdapter(DatasetLabel)


def label_json_schema() -> str:
    return json.dumps(LABEL_ADAPTER.json_schema(), indent=2) + "\n"


def sidecar_path(image: Path) -> Path:
    return image.with_name(f"{image.stem}.redaction.json")


def load_labels(data_dir: Path = DATA_DIR) -> list[DatasetLabel]:
    labels = []
    for path in sorted(data_dir.glob("*.json")):
        if path.name.endswith(".redaction.json"):
            continue
        try:
            label = LABEL_ADAPTER.validate_json(path.read_text(encoding="utf-8"))
        except ValidationError as error:
            # Only locations and messages: a bad label may hold personal data.
            problems = "; ".join(
                f"{'.'.join(map(str, e['loc'][1:]))}: {e['msg']}"
                for e in error.errors(include_input=False)
                if e["type"] != "extra_forbidden"
            )
            raise ValueError(f"{path.name}: invalid label ({problems or 'unknown key'})") from None
        if label.id != path.stem:
            raise ValueError(f"{path.name}: id does not match the file name")
        labels.append(label)
    return labels


def check_dataset(data_dir: Path = DATA_DIR) -> list[str]:
    """Return every reason this folder must not be committed (empty = fine)."""
    problems = []
    expected: set[str] = set()
    for label in load_labels(data_dir):
        image = data_dir / label.image
        expected |= {f"{label.id}.json", label.image}
        if not image.is_file():
            problems.append(f"{label.id}: image is missing")
            continue
        if label.synthetic:
            if not label.id.startswith("synthetic-"):
                problems.append(f"{label.id}: a synthetic id must start with 'synthetic-'")
            continue
        sidecar = sidecar_path(image)
        expected.add(sidecar.name)
        if not sidecar.is_file():
            problems.append(f"{label.id}: real image without a redaction record")
            continue
        recorded = json.loads(sidecar.read_text(encoding="utf-8")).get("sha256")
        if recorded != hashlib.sha256(image.read_bytes()).hexdigest():
            problems.append(f"{label.id}: image changed after redaction")
    extra = sorted(p.name for p in data_dir.iterdir() if p.name not in expected)
    # Names are not echoed: a stray original may be named after its owner.
    if extra:
        problems.append(f"{len(extra)} file(s) that belong to no label")
    return problems


if __name__ == "__main__":
    SCHEMA_PATH.write_text(label_json_schema(), encoding="utf-8")
