"""The optional-with-reason wrapper used by every extracted field."""

from typing import Generic, Self, TypeVar

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)
from pydantic import Field as PydanticField

T = TypeVar("T")


class Evidence(BaseModel):
    """Where on the document a value was read from."""

    # hide_input_in_errors: inputs are document content and must not reach logs.
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    page: int = PydanticField(ge=1)
    quote: str = PydanticField(min_length=1)


class Field(BaseModel, Generic[T]):
    """A value with its evidence, or None with the reason it is missing."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    value: T | None = None
    evidence: Evidence | None = None
    missing_reason: str | None = None
    # The document has no such line (as opposed to "could not be read"). Absence
    # has no quote, so there is no evidence. Defaults to False so rows stored
    # before this key existed still load.
    not_printed: bool = False

    @model_serializer(mode="wrap")
    def _omit_default_not_printed(self, handler: SerializerFunctionWrapHandler) -> dict:
        # Keep the stored/served JSON of every ordinary field exactly as it was
        # before this key existed; consumers see "not_printed" only when true.
        data = handler(self)
        if not data.get("not_printed"):
            data.pop("not_printed", None)
        return data

    @model_validator(mode="after")
    def _value_or_reason(self) -> Self:
        if self.not_printed:
            if self.value is not None or self.evidence is not None:
                raise ValueError("a not-printed field has no value and no evidence")
        elif self.value is None:
            if not (self.missing_reason or "").strip():
                raise ValueError("a missing value needs a missing_reason")
        elif self.evidence is None:
            raise ValueError("a value needs evidence")
        elif self.missing_reason is not None:
            raise ValueError("a present value cannot have a missing_reason")
        return self


def _must_be_on_the_bill(field: Field) -> Field:
    if field.not_printed:
        raise ValueError("this field cannot be marked not printed")
    return field


# For fields every bill must carry: they can be read or unreadable, never
# "not printed", so no check can treat them as zero.
REQUIRED = AfterValidator(_must_be_on_the_bill)
