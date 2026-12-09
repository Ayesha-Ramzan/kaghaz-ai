"""Settings, read from the environment and `.env` (see `.env.example`)."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # extra="ignore": `.env` is shared with other modules and carries their keys too.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    paperless_url: str = "http://localhost:8010"
    paperless_token: SecretStr = SecretStr("")
    anthropic_api_key: SecretStr = SecretStr("")
    kaghaz_model: str = "claude-sonnet-5-5"
    telegram_bot_token: SecretStr = SecretStr("")
    database_url: str = "sqlite:///data/kaghaz.sqlite3"
    tz: str = "Asia/Karachi"

    # Empty means every protected endpoint refuses requests (fail closed).
    kaghaz_api_token: SecretStr = SecretStr("")
    max_upload_bytes: int = 10 * 1024 * 1024
    ocr_timeout_seconds: float = 300
    ocr_poll_seconds: float = 2


@lru_cache
def get_settings() -> Settings:
    return Settings()
