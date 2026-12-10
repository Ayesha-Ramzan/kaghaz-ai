"""The shape the model answers in, and when its answers are trusted.

Shared by every bill type: a value is kept only if its quote shows it.
"""

import re
from typing import TypeVar

from pydantic import BaseModel, ConfigDict, ValidationError, create_model

from kaghaz.schemas.electricity import Money
from kaghaz.schemas.fields import Evidence

ModelT = TypeVar("ModelT", bound=BaseModel)


class WireField(BaseModel):
    """One field as the model returns it.

    All required and non-nullable: structured output allows at most 16
    union-typed parameters, fewer than the bill has fields. Empty means absent.
    """

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    value: str
    page: int
    quote: str
    missing_reason: str
    not_printed: bool


def wire_model(schema: type[BaseModel]) -> type[BaseModel]:
    """One required `WireField` per field of the schema."""
    return create_model(
        f"Wire{schema.__name__}",
        __config__=ConfigDict(extra="forbid", hide_input_in_errors=True),
        **{name: (WireField, ...) for name in schema.model_fields},
    )


def money_fields(schema: type[BaseModel]) -> frozenset[str]:
    return frozenset(
        name
        for name, info in schema.model_fields.items()
        if info.annotation.model_fields["value"].annotation == (Money | None)
    )


# Credit/negative markers that can sit apart from the digits: "- 500",
# "-Rs.500", "(500)", "CR 500", "500/- CR", "500 (CR)".
_SIGN_BEFORE = re.compile(r"(?:[-\u2212\u2013(]|\bcr\b\.?)\s*(?:(?:rs|pkr)\.?\s*)?$")
_SIGN_AFTER = re.compile(r"\s*(?:/-|/=)?\s*\(?\s*(?:cr\b|[\u2212\u2013]|-(?!\d))")


# Bank statements also mark amounts "DR" (see schemas.household).
_DEBIT = r"(?:dr|debit|od|overdrawn)\b"
_DEBIT_BEFORE = re.compile(rf"\b{_DEBIT}[\s.:)\-]*(?:(?:rs|pkr)\.?\s*)?$")
_DEBIT_AFTER = re.compile(rf"\s*(?:/-|/=)?\s*\(?\s*{_DEBIT}")


def _shows_debit(value: str, quote: str) -> bool:
    value, quote = (" ".join(s.split()).casefold() for s in (value, quote))
    return any(
        _DEBIT_BEFORE.search(quote[: m.start()]) or _DEBIT_AFTER.match(quote[m.end() :])
        for m in re.finditer(re.escape(value), quote)
    )


def _quote_supports(value: str, quote: str, *, money: bool) -> bool:
    """True if every appearance of the value in the quote is that whole value."""
    value, quote = (" ".join(s.split()).casefold() for s in (value, quote))
    found = list(re.finditer(re.escape(value), quote))
    return bool(found) and all(
        _is_whole(quote[: m.start()], value, quote[m.end() :], money=money) for m in found
    )


def _is_whole(before: str, value: str, after: str, *, money: bool) -> bool:
    # Not part of a longer number or date: "345" is not shown by "12,345".
    if value[0].isdigit() and re.search(r"\d[.,/]?$", before) and not before.endswith(" "):
        return False
    if value[-1].isdigit() and re.match(r"[.,/]?\d", after):
        return False
    # Space-grouped digits: "1" is not shown by "1 234".
    if re.fullmatch(r"\d{1,3}", value) and re.match(r" \d{3}(?!\d)", after):
        return False
    if re.match(r"\d{3}(?!\d)", value) and re.search(r"(?<![\d.,/])\d $", before):
        return False
    # A quote showing a credit must not support the same amount as a charge.
    return not (money and (_SIGN_BEFORE.search(before) or _SIGN_AFTER.match(after)))


def _to_field(
    wire: WireField, pages: int, *, money: bool, sided: bool, may_be_absent: bool
) -> dict:
    value, quote = wire.value.strip(), wire.quote.strip()
    if wire.not_printed:
        # Absence cannot be verified by a quote, so be strict about when it is
        # believed: only for optional charge lines and never beside a value.
        # Anything else is treated as unreadable, which the checks call "unsure".
        if may_be_absent and not value and not quote:
            return {"not_printed": True}
        return {"missing_reason": "the model's not-printed claim is not accepted for this field"}
    if not value:
        return {"missing_reason": wire.missing_reason.strip() or "not found on the bill"}
    if not quote or not 1 <= wire.page <= pages:
        return {"missing_reason": "the value came without usable evidence"}
    evidence = Evidence(page=wire.page, quote=quote)
    if not _quote_supports(value, quote, money=money) or (sided and _shows_debit(value, quote)):
        return {"evidence": evidence, "missing_reason": "the quoted text does not show the value"}
    return {"value": value, "evidence": evidence}


def build_fields(
    schema: type[ModelT],
    wire: BaseModel,
    pages: int,
    *,
    optional_charges: frozenset[str],
    signed: frozenset[str] = frozenset(),
    sided: frozenset[str] = frozenset(),
) -> ModelT:
    """Turn the model's answer into the typed document.

    `signed` fields get the credit-marker check that bill money gets; `sided`
    fields also refuse a value whose quote shows an uncopied "DR".
    """
    money = money_fields(schema) | signed | sided
    data = {
        name: _to_field(
            getattr(wire, name),
            pages,
            money=name in money,
            sided=name in sided,
            may_be_absent=name in optional_charges,
        )
        for name in schema.model_fields
    }
    try:
        return schema.model_validate(data)
    except ValidationError as error:
        # An unparseable value costs that field only, not the whole bill.
        for name in {e["loc"][0] for e in error.errors()}:
            data[name] = {
                "evidence": data[name].get("evidence"),
                "missing_reason": "the printed value is not in a recognised format",
            }
        return schema.model_validate(data)
