"""Evidence-based comparisons for gas bills."""

from decimal import Decimal

from kaghaz.checks.electricity import MONEY_TOLERANCE
from kaghaz.checks.findings import Evidence, EvidenceItem, Finding
from kaghaz.schemas.fields import Field
from kaghaz.schemas.gas import GasBill


def _item(name: str, field: Field[Decimal], document_id: int | None = None) -> EvidenceItem:
    assert field.value is not None and field.evidence is not None
    return EvidenceItem(
        field=name,
        value=format(field.value, "f"),
        page=field.evidence.page,
        quote=field.evidence.quote,
        document_id=document_id,
    )


def check_printed_surcharge(bill: GasBill) -> Finding:
    fields = {
        "amount_within_due_date": bill.amount_within_due_date,
        "amount_after_due_date": bill.amount_after_due_date,
        "late_payment_surcharge": bill.late_payment_surcharge,
    }
    items = [_item(name, field) for name, field in fields.items() if field.value is not None]
    missing = [name for name, field in fields.items() if field.value is None]
    if missing:
        return Finding(
            code="printed_surcharge", status="unsure", severity="info", confidence="low",
            title="The printed late surcharge could not be checked",
            evidence=Evidence(items=items, missing_fields=missing),
        )
    within = bill.amount_within_due_date.value
    after = bill.amount_after_due_date.value
    surcharge = bill.late_payment_surcharge.value
    assert within is not None and after is not None and surcharge is not None
    matches = abs(after - within - surcharge) <= MONEY_TOLERANCE
    return Finding(
        code="printed_surcharge",
        status="ok" if matches else "flagged",
        severity="info" if matches else "warning",
        confidence="high" if matches else "medium",
        title="The late surcharge adds up" if matches else "The increase differs from the printed late surcharge",
        evidence=Evidence(items=items, arithmetic=f"{after} − {within} = {after - within}, printed surcharge {surcharge}"),
    )


def check_gas_history(
    bill: GasBill, previous: GasBill, previous_id: int,
) -> Finding | None:
    current_energy, previous_energy = bill.energy_mmbtu.value, previous.energy_mmbtu.value
    if current_energy is None or previous_energy is None or previous_energy <= 0:
        return None
    if current_energy < previous_energy * Decimal("1.5"):
        return None
    change = (current_energy / previous_energy - 1) * 100
    return Finding(
        code="consumption_jump", status="flagged", severity="info", confidence="medium",
        title="Gas energy use rose compared with the previous billing month",
        evidence=Evidence(
            items=[
                _item("energy_mmbtu", bill.energy_mmbtu),
                _item("energy_mmbtu", previous.energy_mmbtu, previous_id),
            ],
            arithmetic=f"{previous_energy} MMBTU → {current_energy} MMBTU (up {change:.1f}%)",
        ),
    )
