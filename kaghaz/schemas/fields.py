"""The optional-with-reason wrapper used by every extracted field."""

from typing import Generic, Self, TypeVar

from pydantic import BaseModel, ConfigDict, model_validator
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

    @model_validator(mode="after")
    def _value_or_reason(self) -> Self:
        if self.value is None:
            if not (self.missing_reason or "").strip():
                raise ValueError("a missing value needs a missing_reason")
        elif self.evidence is None:
            raise ValueError("a value needs evidence")
        elif self.missing_reason is not None:
            raise ValueError("a present value cannot have a missing_reason")
        return self
