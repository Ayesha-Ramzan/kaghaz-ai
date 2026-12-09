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
)

from kaghaz.schemas.electricity import ElectricityBill
from kaghaz.schemas.parsing import parse_date, parse_money, parse_month, parse_quantity

DATA_DIR = Path(__file__).parent / "data"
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
PARSERS = {
    "date": parse_date,
    "month": parse_month,
    "money": parse_money,
    "quantity": parse_quantity,
}
# Redacted on every real bill, so there is nothing left on the image to label.
PERSONAL_FIELDS = ("reference_number", "consumer_number")

# Strings only: a JSON number would become a float, and money is never a float.
LabelFields = create_model(
    "LabelFields",
    __config__=ConfigDict(extra="forbid", hide_input_in_errors=True),
    **{name: (str | None, ...) for name in FIELD_NAMES},
)


class Label(BaseModel):
    """One document's ground truth. null means "not readable on the image"."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    doc_type: Literal["electricity_bill"]
    synthetic: bool
    image: str
    fields: LabelFields

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.image != f"{self.id}.png":
            raise ValueError("image must be <id>.png")
        for name in FIELD_NAMES:
            value = getattr(self.fields, name)
            if value is None:
                continue
            if not value.strip():
                raise ValueError(f"{name}: use null, not an empty string")
            parser = PARSERS.get(FIELD_TYPES[name])
            if parser:
                try:
                    parser(value)
                except ValueError:
                    raise ValueError(f"{name}: not a valid {FIELD_TYPES[name]}") from None
            if not self.synthetic and name in PERSONAL_FIELDS:
                raise ValueError(f"{name}: must be null on a real bill (it is redacted)")
        return self


def label_json_schema() -> str:
    return json.dumps(Label.model_json_schema(), indent=2) + "\n"


def sidecar_path(image: Path) -> Path:
    return image.with_name(f"{image.stem}.redaction.json")


def load_labels(data_dir: Path = DATA_DIR) -> list[Label]:
    labels = []
    for path in sorted(data_dir.glob("*.json")):
        if path.name.endswith(".redaction.json"):
            continue
        try:
            label = Label.model_validate_json(path.read_text(encoding="utf-8"))
        except ValidationError as error:
            # Only locations and messages: a bad label may hold personal data.
            problems = "; ".join(
                f"{'.'.join(map(str, e['loc']))}: {e['msg']}"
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
