"""Typed schemas for the documents Kaghaz reads."""

from kaghaz.schemas.electricity import ElectricityBill
from kaghaz.schemas.fields import Evidence, Field

__all__ = ["ElectricityBill", "Evidence", "Field"]
