"""Consistency checks for an electricity bill (v1: arithmetic, not tariff law).

Pure and deterministic: no I/O, no LLM, no logging. All arithmetic is Decimal.
A check that lacks an input says "unsure" with the missing field names; it never
says "ok" on partial data.
"""

from decimal import Decimal

from kaghaz.checks.findings import Confidence, Evidence, EvidenceItem, Finding, Severity, Status
from kaghaz.schemas.electricity import NOT_PRINTABLE_OK, ElectricityBill

# Bills round each charge to the paisa and sometimes the total to the rupee, so
# a difference of up to one rupee is rounding, not a wrong charge.
MONEY_TOLERANCE = Decimal("1")

# Late-payment surcharge rates differ by company and change over time (about 5%
# to 10% published), so no rate is treated as correct. Only an implied rate
# outside 0 < rate <= this broad band is flagged, and then with low confidence.
SURCHARGE_MAX_PCT = Decimal("25")

# Multiplying factors seen on metered bills are round numbers. Only these make a
# "units are a multiple of the reading difference" doubt; otherwise readings
# 100 -> 101 with 500 units would hide gross overbilling behind "unsure".
MULTIPLYING_FACTORS = frozenset(Decimal(n) for n in (2, 5, 10, 20, 25, 40, 50, 100, 200, 500, 1000))

# Every charge printed on the bill that makes up the amount payable.
COMPONENTS = (
    "energy_charges",
    "fpa",
    "gst",
    "electricity_duty",
    "tv_fee",
    "meter_rent",
    "arrears",
)


def _text(value: Decimal) -> str:
    return format(value, "f")  # never scientific notation


def _signed(value: Decimal) -> str:
    return f"({_text(value)})" if value < 0 else _text(value)


def _read(
    bill: ElectricityBill, names, *, may_be_absent=frozenset()
) -> tuple[dict[str, Decimal], list[EvidenceItem], list[str], list[str]]:
    """Values, evidence, names of unreadable fields, names of not-printed fields.

    Works for any bill type. Only the lines named in `may_be_absent` can be not printed;
    for any other field the flag is ignored and the field counts as unreadable
    (the schema already refuses it there, this is the backstop).
    """
    values: dict[str, Decimal] = {}
    items: list[EvidenceItem] = []
    missing: list[str] = []
    absent: list[str] = []
    for name in names:
        field = getattr(bill, name)
        if field.not_printed and name in may_be_absent:
            absent.append(name)
            continue
        if field.value is None or field.evidence is None:
            missing.append(name)
            continue
        values[name] = field.value
        items.append(
            EvidenceItem(
                field=name,
                value=_text(field.value),
                page=field.evidence.page,
                quote=field.evidence.quote,
            )
        )
    return values, items, missing, absent


def _finding(
    code: str,
    title: str,
    status: Status,
    severity: Severity,
    confidence: Confidence,
    items: list[EvidenceItem],
    arithmetic: str = "",
    missing: list[str] | None = None,
    absent: list[str] | None = None,
) -> Finding:
    return Finding(
        code=code,
        title=title,
        status=status,
        severity=severity,
        confidence=confidence,
        evidence=Evidence(
            items=items,
            arithmetic=arithmetic,
            missing_fields=missing or [],
            not_printed_fields=absent or [],
        ),
    )


def _unsure(code, title, items, missing, arithmetic="", absent=None) -> Finding:
    return _finding(code, title, "unsure", "info", "low", items, arithmetic, missing, absent)


def check_units(bill: ElectricityBill) -> Finding:
    names = ("units", "previous_reading", "present_reading")
    v, items, missing, _ = _read(bill, names)
    if missing:
        return _unsure("units_match", "Units could not be checked against the readings", items, missing)

    used = v["present_reading"] - v["previous_reading"]
    arithmetic = f"{_text(used)} = {_text(v['present_reading'])} - {_text(v['previous_reading'])}"
    if used < 0:
        # A meter that wrapped around or was replaced: not a billing error.
        return _unsure(
            "units_match",
            "The present reading is below the previous reading",
            items,
            [],
            f"{arithmetic}; billed units {_text(v['units'])}",
        )
    if v["units"] == used:
        # Zero units is legitimate (empty house) but also what a failed read looks like.
        confidence = "medium" if used == 0 else "high"
        return _finding(
            "units_match", "Units match the meter readings", "ok", "info", confidence, items, arithmetic
        )
    if used > 0 and v["units"] % used == 0 and v["units"] / used in MULTIPLYING_FACTORS:
        # Meters with a multiplying factor bill a multiple of the reading difference.
        return _unsure(
            "units_match",
            "Billed units are a multiple of the reading difference",
            items,
            [],
            f"billed {_text(v['units'])} units, readings differ by {_text(used)}",
        )
    return _finding(
        "units_match",
        "Billed units differ from the meter readings",
        "flagged",
        "warning",
        "medium",
        items,
        f"billed {_text(v['units'])} units, but {arithmetic}",
    )


def check_components(
    bill, components=COMPONENTS, may_be_absent=NOT_PRINTABLE_OK
) -> Finding:
    # Only the charge lines a bill may lack can be absent; the main charge and the
    # amount payable are always required.
    v, items, missing, absent = _read(
        bill, (*components, "amount_within_due_date"), may_be_absent=may_be_absent
    )
    known = sum((v[n] for n in components if n in v), Decimal(0))
    terms = " + ".join(_signed(v[n]) for n in components if n in v) or "0"
    assumed = "".join(f"; {n} not printed, counted as 0" for n in absent)

    if missing:
        arithmetic = ""
        if "amount_within_due_date" in v:
            arithmetic = (
                f"the readable charges sum to {_text(known)} ({terms}){assumed}; "
                f"the bill's amount within the due date is {_text(v['amount_within_due_date'])}, "
                f"a gap of {_text(v['amount_within_due_date'] - known)}"
            )
        return _unsure(
            "components_sum", "The charges could not be added up", items, missing, arithmetic, absent
        )

    total = v["amount_within_due_date"]
    difference = total - known
    if total == 0 and known == 0:
        # 0 = 0 holds, but a bill with nothing to pay is more likely a failed read.
        return _unsure(
            "components_sum", "Every charge on the bill reads as zero", items, [],
            "all charges and the amount payable are 0", absent,
        )
    arithmetic = f"{_text(known)} = {terms}{assumed}; the bill's amount within the due date is {_text(total)}"
    # A "not printed" claim is the model's and cannot be checked against a quote,
    # so an "ok" that leans on one has less confidence, and a mismatch that leans
    # on one is "unsure", never "flagged".
    confidence = "medium" if absent else "high"
    if abs(difference) <= MONEY_TOLERANCE:
        return _finding(
            "components_sum", "The charges add up to the amount payable", "ok", "info", confidence,
            items, arithmetic, None, absent,
        )
    side = "more" if difference > 0 else "less"
    arithmetic += f"; the bill asks for {_text(abs(difference))} {side} than its charges add up to"
    if absent:
        # The gap is either a wrong charge or a charge wrongly called absent, and
        # the arithmetic cannot tell which. Not enough to accuse the bill.
        return _unsure(
            "components_sum", "The charges do not add up, and a charge was assumed absent",
            items, [],
            arithmetic + "; a charge counted as not printed may be on the bill after all",
            absent,
        )
    return _finding(
        "components_sum", "The charges do not add up to the amount payable", "flagged",
        "problem", "high", items, arithmetic,
    )


def check_surcharge(bill: ElectricityBill) -> Finding:
    v, items, missing, _ = _read(bill, ("amount_within_due_date", "amount_after_due_date"))
    title = "The late payment surcharge could not be checked"
    if missing:
        return _unsure("late_surcharge", title, items, missing)

    within, after = v["amount_within_due_date"], v["amount_after_due_date"]
    surcharge = after - within
    if within <= 0:
        return _unsure(
            "late_surcharge", title, items, [],
            f"the amount within the due date is {_text(within)}, so no rate can be worked out",
        )
    exact_rate = surcharge / within * 100  # compared exactly; rounding is for display only
    shown = exact_rate.quantize(Decimal("0.01"))
    arithmetic = f"{_text(surcharge)} = {_text(after)} - {_text(within)}, which is {shown}% of {_text(within)}"
    if surcharge <= 0:
        return _finding(
            "late_surcharge", "The amount after the due date is not higher", "flagged", "warning",
            "medium", items, arithmetic,
        )
    if exact_rate > SURCHARGE_MAX_PCT:
        return _finding(
            "late_surcharge", "The late payment surcharge looks unusually high", "flagged",
            "warning", "low", items, arithmetic,
        )
    return _finding(
        "late_surcharge", "The late payment surcharge is in a plausible range", "ok", "info",
        "medium", items, arithmetic,
    )


def check_arrears(bill: ElectricityBill) -> Finding | None:
    v, items, missing, absent = _read(bill, ("arrears",), may_be_absent=NOT_PRINTABLE_OK)
    if absent:
        return None  # no arrears line: nothing to explain, like a zero balance
    if missing:
        return _unsure("arrears_present", "Previous arrears could not be read", items, missing)
    arrears = v["arrears"]
    if arrears == 0:
        return None
    kind = "unpaid balance" if arrears > 0 else "credit"
    return _finding(
        "arrears_present",
        f"The bill carries a previous {kind}",
        "flagged",
        "info",
        "high",
        items,
        f"arrears of {_text(arrears)} are one of the charges included in the amount payable",
    )


def run_checks(bill: ElectricityBill) -> list[Finding]:
    """All checks, in a fixed order. An all-zero-arrears bill has no arrears finding."""
    findings = [
        check_units(bill),
        check_components(bill),
        check_surcharge(bill),
        check_arrears(bill),
    ]
    return [f for f in findings if f is not None]
