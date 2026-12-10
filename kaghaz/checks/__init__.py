"""Consistency checks: charges that do not add up, with the evidence."""

from kaghaz.checks.electricity import MONEY_TOLERANCE, SURCHARGE_MAX_PCT
from kaghaz.checks.electricity import run_checks as run_electricity_checks
from kaghaz.checks.findings import Evidence, EvidenceItem, Finding
from kaghaz.checks.gas import RISE_WORTH_SHOWING_PCT, compare_with_previous, run_gas_checks
from kaghaz.schemas.electricity import ElectricityBill
from kaghaz.schemas.gas import GasBill


def run_checks(bill: ElectricityBill | GasBill) -> list[Finding]:
    """The single-bill checks for whichever bill this is."""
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
