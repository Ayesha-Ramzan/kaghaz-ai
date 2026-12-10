"""Optional copy of a ready document's results into Paperless custom fields.

Best effort: our database is the record, so a failure here changes nothing else.
"""

import logging
from decimal import Decimal

from kaghaz.config import Settings
from kaghaz.paperless import PaperlessClient, PaperlessHTTPError

log = logging.getLogger(__name__)


def _read(fields: dict, name: str) -> str | None:
    """A field's value, only if it was read with evidence."""
    entry = fields.get(name) or {}
    return entry.get("value") if entry.get("evidence") else None


def custom_field_values(settings: Settings, document_type: str, fields: dict) -> dict[int, str]:
    """What to write, by custom field id; empty when sync is not configured."""
    amount = _read(fields, "amount_within_due_date")
    if amount is not None:
        # Paperless "monetary" takes a number with at most two decimals.
        amount = f"{Decimal(amount):.2f}"
    candidates = (
        (settings.paperless_due_date_field_id, _read(fields, "due_date")),
        (settings.paperless_amount_field_id, amount),
        (settings.paperless_type_field_id, document_type),
    )
    return {field_id: value for field_id, value in candidates if field_id and value is not None}


async def sync_custom_fields(
    paperless: PaperlessClient,
    settings: Settings,
    document_id: int,
    paperless_id: int,
    document_type: str,
    fields: dict,
) -> None:
    try:
        values = custom_field_values(settings, document_type, fields)
        if values:
            await paperless.set_custom_fields(paperless_id, values)
    except Exception as exc:  # noqa: BLE001 - never worth failing a read document for
        # Class name and status only: values and response bodies are bill data.
        code = type(exc).__name__
        if isinstance(exc, PaperlessHTTPError):
            code += f" {exc.status_code}"
        log.warning("document %s: Paperless field sync failed (%s)", document_id, code)
