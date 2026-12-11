"""Ground truth format, and the rules a dataset folder must satisfy to be committed."""

import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    create_model,
    model_validator,
)

from kaghaz.schemas.electricity import NOT_PRINTABLE_OK, ElectricityBill
from kaghaz.schemas.gas import GAS_NOT_PRINTABLE_OK, GasBill
from kaghaz.schemas.household import (
    BankStatement,
    RentAgreement,
    parse_balance,
    parse_magnitude,
)
from kaghaz.schemas.parsing import parse_date, parse_money, parse_month, parse_quantity

DATA_DIR = Path(__file__).parent / "data"
DATA_DIRS = {
    "electricity_bill": DATA_DIR,
    "gas_bill": Path(__file__).parent / "gas_data",
    "rent_agreement": Path(__file__).parent / "rent_data",
    "bank_statement": Path(__file__).parent / "bank_data",
}
SCHEMA_PATH = Path(__file__).parent / "label_schema.json"

FIELD_NAMES = tuple(ElectricityBill.model_fields)

_COMMON = {
    "company": "text",
    "consumer_number": "id",
    "billing_month": "month",
    "issue_date": "date",
    "due_date": "date",
    "previous_reading": "quantity",
    "present_reading": "quantity",
}
_SPECIFIC = {
    "reference_number": "id",
    "units": "quantity",
    "energy_mmbtu": "quantity",
    "gross_calorific_value": "quantity",
    "landlord": "text",
    "tenant": "text",
    "rent_payment_day": "quantity",
    "start_date": "date",
    "end_date": "date",
    "increase_clause": "text",
    "notice_clause": "text",
    "renewal_clause": "text",
    "bank_name": "text",
    # A statement's CR/DR mean the opposite of a bill's CR, so these are not "money".
    "opening_balance": "balance",
    "closing_balance": "balance",
    "total_debits": "magnitude",
    "total_credits": "magnitude",
    "total_fees": "magnitude",
}
_SCHEMAS = {
    "electricity_bill": ElectricityBill,
    "gas_bill": GasBill,
    "rent_agreement": RentAgreement,
    "bank_statement": BankStatement,
}
# Whatever is not named above is an amount of money.
TYPES_BY_DOCUMENT = {
    doc_type: {
        name: _COMMON.get(name) or _SPECIFIC.get(name) or "money" for name in schema.model_fields
    }
    for doc_type, schema in _SCHEMAS.items()
}
FIELD_TYPES = TYPES_BY_DOCUMENT["electricity_bill"]
# Charge lines a document may simply not have, as the extraction schemas define them.
NOT_PRINTABLE = {"electricity_bill": NOT_PRINTABLE_OK, "gas_bill": GAS_NOT_PRINTABLE_OK}
PARSERS = {
    "date": parse_date,
    "month": parse_month,
    "money": parse_money,
    "quantity": parse_quantity,
    "balance": parse_balance,
    "magnitude": parse_magnitude,
}
# Redacted on every real document, so there is nothing left on the image to label.
PERSONAL_FIELDS = ("reference_number", "consumer_number", "landlord", "tenant")


class _NotPrinted:
    """The document has no such line, as opposed to one that cannot be read."""

    def __repr__(self) -> str:
        return "NOT_PRINTED"


NOT_PRINTED = _NotPrinted()


def _fields_model(name: str, doc_type: str) -> type[BaseModel]:
    # Strings only: a JSON number would become a float, and money is never a float.
    return create_model(
        name,
        __config__=ConfigDict(extra="forbid", hide_input_in_errors=True),
        **{field: (str | None, ...) for field in TYPES_BY_DOCUMENT[doc_type]},
    )


class Label(BaseModel):
    """One document's ground truth.

    A null field is "not readable on the image", unless it is a charge line named
    in `not_printed`: then the document has no such line.
    """

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    synthetic: bool
    image: str
    not_printed: list[str] = []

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
                raise ValueError(f"{name}: must be null on a real document (it is redacted)")
        # The offending name is not echoed: it is whatever was typed into the file.
        if not set(self.not_printed) <= NOT_PRINTABLE.get(self.doc_type, frozenset()):
            raise ValueError("not_printed: only optional charge lines of this type")
        if any(getattr(self.fields, name) is not None for name in self.not_printed):
            raise ValueError("not_printed: a listed field must be null")
        return self

    def expected(self, name: str) -> object:
        return NOT_PRINTED if name in self.not_printed else getattr(self.fields, name)


class ElectricityLabel(Label):
    doc_type: Literal["electricity_bill"]
    fields: _fields_model("ElectricityFields", "electricity_bill")


class GasLabel(Label):
    doc_type: Literal["gas_bill"]
    fields: _fields_model("GasFields", "gas_bill")


class RentLabel(Label):
    doc_type: Literal["rent_agreement"]
    fields: _fields_model("RentFields", "rent_agreement")


class BankLabel(Label):
    doc_type: Literal["bank_statement"]
    fields: _fields_model("BankFields", "bank_statement")


_LABEL = TypeAdapter(
    Annotated[
        ElectricityLabel | GasLabel | RentLabel | BankLabel, Field(discriminator="doc_type")
    ]
)


def label_json_schema() -> str:
    return json.dumps(_LABEL.json_schema(), indent=2) + "\n"


def sidecar_path(image: Path) -> Path:
    return image.with_name(f"{image.stem}.redaction.json")


def load_labels(data_dir: Path = DATA_DIR) -> list[Label]:
    labels = []
    for path in sorted(data_dir.glob("*.json")):
        if path.name.endswith(".redaction.json"):
            continue
        try:
            label = _LABEL.validate_json(path.read_text(encoding="utf-8"))
        except ValidationError as error:
            # Only locations and messages: a bad label may hold personal data.
            problems = "; ".join(
                # An unknown-tag message quotes the input, so it is replaced.
                "doc_type: missing or unknown"
                if e["type"].startswith("union_tag")
                else f"{'.'.join(map(str, e['loc'][1:]))}: {e['msg']}"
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
