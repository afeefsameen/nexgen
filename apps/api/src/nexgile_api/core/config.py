"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for Nexgile-WealthAgent API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "Nexgile-WealthAgent"
    app_debug: bool = False

    database_url: str = "sqlite+aiosqlite:///./var/nexgile.db"
    storage_root: Path = Path("./var/storage")

    # NEEDS_EXPERT_REVIEW: baseline session & rate-limit thresholds
    session_secret_key: str = "dev-only-change-before-production-32bytes"
    session_ttl_minutes: int = 30
    rate_limit_max_requests: int = 120
    rate_limit_window_seconds: int = 60

    oidc_mode: str = "mock"
    email_mode: str = "log"
    sms_mode: str = "log"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
