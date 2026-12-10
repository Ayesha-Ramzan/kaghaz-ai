"""Consistency checks for a gas bill. Same rules as electricity: pure, Decimal,
"unsure" when an input is lacking.
"""

import re
from decimal import Decimal

from kaghaz.checks.electricity import (
    MONEY_TOLERANCE,
    _finding,
    _read,
    _text,
    _unsure,
    check_arrears,
    check_components,
    check_surcharge,
)
from kaghaz.checks.findings import Finding
from kaghaz.schemas.gas import GAS_NOT_PRINTABLE_OK, GasBill

GAS_COMPONENTS = ("gas_charges", "fixed_charges", "gst", "meter_rent", "arrears")

# A rise of this much over the previous month is worth showing the user. It is
# not evidence of a wrong charge: domestic gas use is seasonal (heating, geysers),
# so one month's change alone is never flagged.
RISE_WORTH_SHOWING_PCT = Decimal("50")


def check_gas_components(bill: GasBill) -> Finding:
    finding = check_components(bill, GAS_COMPONENTS, GAS_NOT_PRINTABLE_OK)
    if finding.status != "flagged":
        return finding
    # Gas bills can carry lines this schema does not read (instalments, other
    # charges), which would explain a gap, so it is a warning, not a verdict.
    evidence = finding.evidence.model_copy(
        update={
            "arithmetic": finding.evidence.arithmetic
            + "; the bill may carry a charge line that was not read"
        }
    )
    return finding.model_copy(
        update={"severity": "warning", "confidence": "medium", "evidence": evidence}
    )


def check_gas_surcharge(bill: GasBill) -> Finding:
    """After-due minus within-due against the printed surcharge line.

    Without such a line, the same broad plausibility band as electricity.
    """
    v, items, missing, absent = _read(
        bill,
        ("amount_within_due_date", "amount_after_due_date", "late_payment_surcharge"),
        may_be_absent=frozenset({"late_payment_surcharge"}),
    )
    if absent:
        return check_surcharge(bill)
    if missing:
        return _unsure(
            "late_surcharge", "The late payment surcharge could not be checked", items, missing
        )
    within, after = v["amount_within_due_date"], v["amount_after_due_date"]
    printed = v["late_payment_surcharge"]
    if within <= 0:
        # Zero or a credit: "0 - 0 = 0" would pass without showing anything.
        return _unsure(
            "late_surcharge", "The late payment surcharge could not be checked", items, [],
            f"the amount within the due date is {_text(within)}",
        )
    increase = after - within
    arithmetic = (
        f"{_text(increase)} = {_text(after)} - {_text(within)}; "
        f"printed late payment surcharge {_text(printed)}"
    )
    # abs() also covers an after-due amount a few paisa below: that is rounding.
    if printed >= 0 and abs(increase - printed) <= MONEY_TOLERANCE:
        return _finding(
            "late_surcharge", "The late payment surcharge adds up", "ok", "info",
            "high" if printed > 0 else "medium", items, arithmetic,
        )
    return _finding(
        "late_surcharge", "The amount after the due date does not match the printed surcharge",
        "flagged", "warning", "medium", items, arithmetic,
    )


def run_gas_checks(bill: GasBill) -> list[Finding]:
    findings = [check_gas_components(bill), check_gas_surcharge(bill), check_arrears(bill)]
    return [f for f in findings if f is not None]


def _company(name: str) -> str | None:
    """Which of the two utilities this is, or None if that cannot be told."""
    plain = re.sub(r"[^a-z]", "", name.casefold())
    if "sngpl" in plain or "northern" in plain:
        return "sngpl"
    if "ssgc" in plain or "southern" in plain:
        return "ssgc"
    return None


def _account(number: str) -> str | None:
    """A comparable consumer number, or None if it cannot identify an account.

    Blank, "N/A" or masked numbers would otherwise match each other and copy one
    household's figures into another's finding.
    """
    plain = re.sub(r"[\s-]", "", number).casefold()
    if sum(ch.isdigit() for ch in plain) < 6 or "*" in plain or "xx" in plain:
        return None
    return plain


def compare_with_previous(bill: GasBill, previous: GasBill, *, previous_id: int) -> Finding:
    """Energy and amount payable against the same account's previous month.

    Pure: the caller loads both bills. Never "flagged".
    """
    code = "previous_month"
    cannot = "This bill could not be compared with the previous month"

    def unsure_missing(names: tuple[str, ...]) -> Finding | None:
        missing = [n for n in names if getattr(bill, n).value is None]
        missing += [f"previous.{n}" for n in names if getattr(previous, n).value is None]
        return _unsure(code, cannot, [], missing) if missing else None

    if finding := unsure_missing(("company", "consumer_number", "billing_month")):
        return finding
    keys = [
        (_company(b.company.value), _account(b.consumer_number.value)) for b in (bill, previous)
    ]
    if any(part is None for key in keys for part in key):
        return _unsure(code, "The account on one of the bills could not be identified", [], [])
    if keys[0] != keys[1]:
        # No values from the other bill: it may belong to someone else.
        return _unsure(code, "The earlier bill is for a different account", [], [])
    month, earlier = bill.billing_month.value, previous.billing_month.value
    if (month.year - earlier.year) * 12 + month.month - earlier.month != 1:
        return _unsure(code, "The earlier bill is not for the month just before", [], [])

    names = ("energy_mmbtu", "amount_within_due_date")
    if finding := unsure_missing(names):
        return finding
    now, items, _, _ = _read(bill, names)
    before, previous_items, _, _ = _read(previous, names)
    items += [item.model_copy(update={"document_id": previous_id}) for item in previous_items]
    if any(before[n] <= 0 or now[n] <= 0 for n in names):
        return _unsure(code, cannot, items, [], "a figure is zero or a credit")

    change = {n: (now[n] - before[n]) / before[n] * 100 for n in names}
    arithmetic = (
        f"energy {_text(before['energy_mmbtu'])} -> {_text(now['energy_mmbtu'])} MMBTU "
        f"({change['energy_mmbtu']:+.1f}%); amount payable "
        f"{_text(before['amount_within_due_date'])} -> {_text(now['amount_within_due_date'])} "
        f"({change['amount_within_due_date']:+.1f}%), which includes any arrears"
    )
    if max(change.values()) >= RISE_WORTH_SHOWING_PCT:
        return _unsure(
            code,
            "Much higher than last month; one month cannot show whether a charge is wrong",
            items,
            [],
            arithmetic,
        )
    return _finding(
        code, "No large rise since last month", "ok", "info", "medium", items, arithmetic
    )
