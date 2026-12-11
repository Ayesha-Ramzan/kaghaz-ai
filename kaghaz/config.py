"""Settings, read from the environment and `.env` (see `.env.example`)."""

from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_MODEL = "gemini-3.8-flash"


class Settings(BaseSettings):
    # extra="ignore": `.env` is shared with other modules and carries their keys too.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    paperless_url: str = "http://localhost:8010"
    paperless_token: SecretStr = SecretStr("")
    # Optional copy of results into Paperless custom fields (ids as Paperless
    # numbers them). Unset: nothing is written back.
    paperless_due_date_field_id: int | None = Field(None, gt=0)
    paperless_amount_field_id: int | None = Field(None, gt=0)
    paperless_type_field_id: int | None = Field(None, gt=0)
    gemini_api_key: SecretStr = SecretStr("")
    kaghaz_model: str = DEFAULT_MODEL
    # The URL itself is the secret (it ends in the webhook token). Empty means
    # reminders are planned but nothing is sent.
    discord_webhook_url: SecretStr = SecretStr("")
    database_url: str = "sqlite:///data/kaghaz.sqlite3"
    tz: str = "Asia/Karachi"

    # Empty means every protected endpoint refuses requests (fail closed).
    kaghaz_api_token: SecretStr = SecretStr("")
    max_upload_bytes: int = 10 * 1024 * 1024
    ocr_timeout_seconds: float = 300
    ocr_poll_seconds: float = 2

    # Days before the due date to remind on (0 = the day itself). As an env var
    # this is JSON: REMINDER_DAYS=[3,0].
    reminder_days: list[int] = [3, 0]
    # The same for the end of a rent agreement, much earlier so there is time to act.
    renewal_reminder_days: list[int] = [30, 7, 0]
    # gt=0: a zero tick would spin on the database, zero attempts would send nothing.
    reminder_tick_seconds: float = Field(60, gt=0)
    # A failed send is retried after this gap (or Discord's retry_after, if longer),
    # at most reminder_max_attempts times in total.
    reminder_retry_seconds: float = Field(300, ge=0)
    reminder_max_attempts: int = Field(5, gt=0)

    @field_validator(
        "paperless_due_date_field_id",
        "paperless_amount_field_id",
        "paperless_type_field_id",
        mode="before",
    )
    @classmethod
    def _blank_is_unset(cls, value: object) -> object:
        # `NAME=` left empty in `.env` must not stop the server from starting.
        return None if value == "" else value

    @field_validator("reminder_days", "renewal_reminder_days")
    @classmethod
    def _sane_days(cls, days: list[int]) -> list[int]:
        if any(day < 0 for day in days):
            raise ValueError("reminder days cannot be negative")
        return sorted(set(days), reverse=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
