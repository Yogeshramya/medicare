"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
import tempfile
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent
IS_SERVERLESS = bool(os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))
RUNTIME_DIR = Path(tempfile.gettempdir()) / "medicare" if IS_SERVERLESS else BASE_DIR
EXPORTS_DIR = RUNTIME_DIR / "exports"
LOGS_DIR = RUNTIME_DIR / "logs"

# Load .env from backend directory if present; never fail if running tests with injected env.
load_dotenv(dotenv_path=BASE_DIR / ".env", override=False)


class ConfigurationError(RuntimeError):
    """Raised when required configuration values are missing or invalid."""


class Settings(BaseSettings):
    """Validated runtime settings for the MediCare API server."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    mongodb_uri: str = Field(default="", alias="MONGODB_URI")
    database_name: str = Field(default="medicare_db", alias="DATABASE_NAME")
    jwt_secret_key: str = Field(default="", alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_expire_minutes: int = Field(default=60 * 24 * 7, alias="JWT_EXPIRE_MINUTES")
    app_name: str = Field(default="MediCare", alias="APP_NAME")
    app_timezone: str = Field(default="Asia/Kolkata", alias="APP_TIMEZONE")
    reminder_interval_seconds: int = Field(default=10, alias="REMINDER_INTERVAL_SECONDS")
    default_language: str = Field(default="en", alias="DEFAULT_LANGUAGE")
    cors_allow_origins: str = Field(default="*", alias="CORS_ALLOW_ORIGINS")
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    debug: bool = Field(default=False, alias="DEBUG")

    @field_validator("app_timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Invalid APP_TIMEZONE: {value}") from exc
        return value

    @field_validator("default_language")
    @classmethod
    def validate_language(cls, value: str) -> str:
        if value not in {"en", "ta"}:
            raise ValueError("DEFAULT_LANGUAGE must be 'en' or 'ta'")
        return value

    @field_validator("reminder_interval_seconds")
    @classmethod
    def validate_interval(cls, value: int) -> int:
        if not 5 <= value <= 60:
            raise ValueError("REMINDER_INTERVAL_SECONDS must be between 5 and 60")
        return value

    def validate_required_for_runtime(self) -> None:
        """Ensure mandatory secrets and database URI are present before serving traffic."""
        if not self.mongodb_uri or "USERNAME:PASSWORD" in self.mongodb_uri:
            raise ConfigurationError(
                "MONGODB_URI is not configured. Copy .env.example to .env and set a valid MongoDB Atlas or local URI."
            )
        if (
            not self.jwt_secret_key
            or self.jwt_secret_key.startswith("REPLACE_")
            or len(self.jwt_secret_key) < 24
        ):
            raise ConfigurationError(
                "JWT_SECRET_KEY must be set in .env with at least 24 characters."
            )
        if not self.database_name.strip():
            raise ConfigurationError("DATABASE_NAME cannot be empty.")

    @property
    def cors_origins_list(self) -> list[str]:
        raw = self.cors_allow_origins.strip()
        if raw == "*":
            return ["*"]
        return [item.strip() for item in raw.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    for directory in (EXPORTS_DIR, LOGS_DIR):
        try:
            directory.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
    return Settings()


def reset_settings_cache() -> None:
    """Clear settings cache (used by tests when overriding env vars)."""
    get_settings.cache_clear()
