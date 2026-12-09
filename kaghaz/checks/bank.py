"""Read the evidence behind fees and possible repeat payments in a statement."""

import re
from collections import defaultdict

from kaghaz.checks.findings import Evidence, EvidenceItem, Finding
from kaghaz.extract.household import Debit
from kaghaz.schemas.household import BankStatement

_FEE_WORDS = re.compile(r"\b(?:fee|fees|charges?|commission)\b", re.IGNORECASE)


def _debit_item(debit: Debit) -> EvidenceItem:
    amount, evidence = debit.amount.value, debit.amount.evidence
    assert amount is not None and evidence is not None
    return EvidenceItem(field="bank_transaction", value=format(amount, "f"), page=evidence.page, quote=evidence.quote)


def bank_findings(statement: BankStatement, debits: tuple[Debit, ...]) -> list[Finding]:
    findings = []
    balance_fields = {
        "opening_balance": statement.opening_balance, "total_credits": statement.total_credits,
        "total_debits": statement.total_debits, "closing_balance": statement.closing_balance,
    }
    if all(field.value is not None and field.evidence is not None for field in balance_fields.values()):
        opening, credits, outflows, closing = (field.value for field in balance_fields.values())
        assert opening is not None and credits is not None and outflows is not None and closing is not None
        calculated = opening + abs(credits) - abs(outflows)
        matches = calculated == closing
        items = [
            EvidenceItem(field=name, value=format(field.value, "f"), page=field.evidence.page, quote=field.evidence.quote)
            for name, field in balance_fields.items()
        ]
        findings.append(Finding(
            code="statement_balance", status="ok" if matches else "flagged",
            severity="info" if matches else "warning", confidence="medium",
            title="The closing balance adds up" if matches else "The printed totals differ from the closing balance",
            evidence=Evidence(items=items, arithmetic=f"{opening} + {abs(credits)} − {abs(outflows)} = {calculated}; closing balance {closing}"),
        ))

    fees, transfers = [], defaultdict(list)
    for debit in debits:
        descriptor = debit.description.value
        assert descriptor is not None
        if _FEE_WORDS.search(descriptor):
            fees.append(debit)
        else:
            transfers[" ".join(descriptor.casefold().split()), debit.amount.value].append(debit)
    if fees:
        findings.append(Finding(
            code="statement_fees", status="flagged", severity="info", confidence="medium",
            title="Fee entries found in the statement",
            evidence=Evidence(items=[_debit_item(debit) for debit in fees]),
        ))

    recurring = []
    for rows in transfers.values():
        rows.sort(key=lambda row: row.date.value)
        for earlier, later in zip(rows, rows[1:]):
            assert earlier.date.value is not None and later.date.value is not None
            if 25 <= (later.date.value - earlier.date.value).days <= 35:
                recurring.extend((_debit_item(earlier), _debit_item(later)))
                break
    if recurring:
        findings.append(Finding(
            code="recurring_payments", status="flagged", severity="info", confidence="medium",
            title="Possible monthly payments with the same description and amount",
            evidence=Evidence(items=recurring),
        ))
    return findings
