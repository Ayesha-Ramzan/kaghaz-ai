"""Checks on a PKR bank statement. Pure, Decimal, "unsure" when lacking input."""

import re
from decimal import Decimal

from kaghaz.checks.electricity import MONEY_TOLERANCE, _finding, _read, _text, _unsure
from kaghaz.checks.findings import EvidenceItem, Finding
from kaghaz.schemas.household import BankStatement, Debit

_FEE = re.compile(r"\b(?:fee|fees|charge|charges|chg|chgs|chrg|chrgs|commission)\b", re.IGNORECASE)
# Cash withdrawals name a machine or a branch, not someone being paid.
_CASH = re.compile(r"\b(?:atm|cash|wdl|wd|withdrawal|withdrawl)\b", re.IGNORECASE)
# Amounts this close count as the same payment (rates and taxes drift a little).
SIMILAR_AMOUNT_PCT = Decimal("5")
# Two purchases on 31 January and 1 February are not a monthly payment.
MIN_DAYS_APART = 20
# Words that describe how money moved, not who it went to.
_NOT_A_PAYEE = frozenset(
    "atm cash withdrawal transfer funds fund ibft raast online pos purchase payment debit card "
    "cheque chq ref no txn transaction to from via internet banking mobile app ft pur link".split()
)


def check_balance(statement: BankStatement) -> Finding:
    names = ("opening_balance", "total_credits", "total_debits", "closing_balance")
    v, items, missing, _ = _read(statement, names)
    if missing:
        return _unsure("statement_balance", "The balance could not be checked", items, missing)
    expected = v["opening_balance"] + v["total_credits"] - v["total_debits"]
    arithmetic = (
        f"{_text(expected)} = {_text(v['opening_balance'])} + {_text(v['total_credits'])} - "
        f"{_text(v['total_debits'])}; closing balance {_text(v['closing_balance'])}"
    )
    if all(value == 0 for value in v.values()):
        return _unsure(
            "statement_balance", "Every total on the statement reads as zero", items, [], arithmetic
        )
    if abs(expected - v["closing_balance"]) <= MONEY_TOLERANCE:
        return _finding(
            "statement_balance", "The closing balance adds up", "ok", "info", "high", items,
            arithmetic,
        )
    return _finding(
        "statement_balance", "The printed totals do not give the closing balance", "flagged",
        "warning", "medium", items, arithmetic,
    )


def _item(debit: Debit) -> EvidenceItem:
    return EvidenceItem(
        field="debit",
        value=_text(debit.amount),
        page=debit.evidence.page,
        quote=debit.evidence.quote,
    )


def check_fees(statement: BankStatement, debits: tuple[Debit, ...]) -> Finding:
    v, items, missing, _ = _read(statement, ("total_fees",))
    lines = [d for d in debits if _FEE.search(d.description)]
    items += [_item(d) for d in lines]
    if not lines:
        missing = [*missing, "fee_lines"]
    if missing:
        return _unsure("statement_fees", "Fees could not be compared", items, missing)
    total, listed = v["total_fees"], sum((d.amount for d in lines), Decimal(0))
    arithmetic = f"fee lines read add up to {_text(listed)}; printed fee total {_text(total)}"
    if abs(listed - total) <= MONEY_TOLERANCE:
        return _finding(
            "statement_fees", "The fee lines match the fee total", "ok", "info", "medium", items,
            arithmetic,
        )
    if listed < total:
        # Rows can be unread (page cap, unclear print), so this proves nothing.
        return _unsure(
            "statement_fees", "Not all fees in the total were found as lines", items, [], arithmetic
        )
    if any(d.amount > total + MONEY_TOLERANCE for d in lines):
        # One line above the whole total is likelier a school or tuition fee paid
        # from the account than a bank fee.
        return _unsure(
            "statement_fees", "A fee line may not be a bank fee", items, [], arithmetic
        )
    # Low: which rows are fees is judged from their wording.
    return _finding(
        "statement_fees", "The fee lines add up to more than the fee total", "flagged", "warning",
        "low", items, arithmetic,
    )


def _payee(description: str) -> str:
    words = re.findall(r"[^\W\d_]+", description.casefold())
    return " ".join(w for w in words if len(w) > 1 and w not in _NOT_A_PAYEE)


def _similar(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) <= max(MONEY_TOLERANCE, max(a, b) * SIMILAR_AMOUNT_PCT / 100)


def check_recurring(debits: tuple[Debit, ...]) -> list[Finding]:
    """One note per payee paid a similar amount in different months. Never a problem."""
    if not debits:
        return [
            _unsure("recurring_payment", "No payment lines were read", [], ["debit_lines"])
        ]
    by_payee: dict[str, list[Debit]] = {}
    for debit in debits:
        payee = _payee(debit.description)
        if len(payee) >= 3 and not (_FEE.search(debit.description) or _CASH.search(debit.description)):
            by_payee.setdefault(payee, []).append(debit)

    findings = []
    for rows in by_payee.values():
        rows.sort(key=lambda d: d.date)
        repeated: list[Debit] = []
        for row in rows:
            earlier = [
                other
                for other in rows
                if (other.date.year, other.date.month) != (row.date.year, row.date.month)
                and abs((row.date - other.date).days) >= MIN_DAYS_APART
                and _similar(row.amount, other.amount)
            ]
            if earlier:
                repeated.append(row)
        if repeated:
            findings.append(
                _finding(
                    "recurring_payment", "Possible recurring payment", "flagged", "info", "low",
                    [_item(d) for d in repeated],
                    "similar amounts to the same payee in different months: "
                    + ", ".join(f"{d.date.isoformat()} {_text(d.amount)}" for d in repeated),
                )
            )
    return findings


def run_bank_checks(statement: BankStatement, debits: tuple[Debit, ...]) -> list[Finding]:
    return [check_balance(statement), check_fees(statement, debits), *check_recurring(debits)]
