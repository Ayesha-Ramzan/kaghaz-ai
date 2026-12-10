"""Consistency checks: charges that do not add up, with the evidence."""

from kaghaz.checks.bank import run_bank_checks
from kaghaz.checks.electricity import MONEY_TOLERANCE, SURCHARGE_MAX_PCT
from kaghaz.checks.electricity import run_checks as run_electricity_checks
from kaghaz.checks.findings import Evidence, EvidenceItem, Finding
from kaghaz.checks.gas import RISE_WORTH_SHOWING_PCT, compare_with_previous, run_gas_checks
from kaghaz.schemas.electricity import ElectricityBill
from kaghaz.schemas.gas import GasBill
from kaghaz.schemas.household import BankStatement, Debit, RentAgreement


def run_checks(
    bill: ElectricityBill | GasBill | RentAgreement | BankStatement,
    *,
    debits: tuple[Debit, ...] = (),
) -> list[Finding]:
    """The single-document checks for whichever document this is.

    Pass `DocumentExtraction.debits` for a bank statement. Rent agreements have
    no arithmetic to check.
    """
    if isinstance(bill, BankStatement):
        return run_bank_checks(bill, debits)
    if isinstance(bill, RentAgreement):
        return []
    if isinstance(bill, GasBill):
        return run_gas_checks(bill)
    if isinstance(bill, ElectricityBill):
        return run_electricity_checks(bill)
    raise TypeError("no checks for this document type")


__all__ = [
    "MONEY_TOLERANCE",
    "RISE_WORTH_SHOWING_PCT",
    "SURCHARGE_MAX_PCT",
    "Evidence",
    "EvidenceItem",
    "Finding",
    "compare_with_previous",
    "run_checks",
]
