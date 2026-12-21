"""Application settings loaded strictly from environment variables."""

from functools import lru_cache
import logging
from pathlib import Path
import secrets
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)
BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def normalize_postgres_url(url: str) -> str:
    """Normalize standard PostgreSQL / Neon URLs for SQLAlchemy + psycopg3."""
    trimmed = url.strip()
    if trimmed.startswith("postgres://"):
        return "postgresql+psycopg://" + trimmed[len("postgres://") :]
    if trimmed.startswith("postgresql://"):
        return "postgresql+psycopg://" + trimmed[len("postgresql://") :]
    return trimmed


class Settings(BaseSettings):
    """Typed environment settings for TrustLoop API."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "TrustLoop API"
    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_version: str = "0.1.0"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # Database (Neon PostgreSQL)
    database_url: str = ""
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_recycle: int = 300
    db_echo: bool = False

    # Security & JWT
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    identifier_hash_pepper: str = ""

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # AI Provider (Google Gemini API - backend only)
    llm_provider: Literal["gemini", "none"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    # Platform modes
    demo_mode: bool = True
    max_upload_size_mb: int = 5

    @field_validator("database_url", mode="before")
    @classmethod
    def _clean_database_url(cls, value: str) -> str:
        return (value or "").strip()

    @model_validator(mode="after")
    def _validate_secrets(self) -> "Settings":
        placeholder_markers = ("CHANGE_ME", "YOUR_SECRET", "example_secret")
        jwt_missing = not self.jwt_secret_key or any(
            m in self.jwt_secret_key for m in placeholder_markers
        )
        pepper_missing = not self.identifier_hash_pepper or any(
            m in self.identifier_hash_pepper for m in placeholder_markers
        )

        if self.app_env in ("staging", "production"):
            if jwt_missing:
                raise ValueError(
                    "JWT_SECRET_KEY must be set to a strong secret in staging/production."
                )
            if pepper_missing:
                raise ValueError(
                    "IDENTIFIER_HASH_PEPPER must be set in staging/production."
                )
            if not self.is_database_configured:
                raise ValueError(
                    "DATABASE_URL must be configured for staging/production."
                )
        else:
            if jwt_missing:
                self.jwt_secret_key = secrets.token_urlsafe(48)
                logger.warning(
                    "JWT_SECRET_KEY is not configured; using an ephemeral secret for this %s process. "
                    "Set JWT_SECRET_KEY in backend/.env for persistent sessions.",
                    self.app_env,
                )
            if pepper_missing:
                self.identifier_hash_pepper = secrets.token_urlsafe(32)
                logger.warning(
                    "IDENTIFIER_HASH_PEPPER is not configured; using an ephemeral pepper for this %s process.",
                    self.app_env,
                )
        return self

    @property
    def is_database_configured(self) -> bool:
        """Return True if DATABASE_URL looks like a real (non-placeholder) URL."""
        if not self.database_url:
            return False
        placeholders = ("USER:PASSWORD@HOST", "CHANGE_ME", "<password>")
        return not any(token in self.database_url for token in placeholders)

    @property
    def sqlalchemy_database_url(self) -> str:
        """Return SQLAlchemy-ready connection string."""
        return normalize_postgres_url(self.database_url)

    @property
    def is_gemini_configured(self) -> bool:
        """Return True when Google Gemini API key is configured server-side."""
        return self.llm_provider == "gemini" and bool(self.gemini_api_key.strip())

    @property
    def ai_mode(self) -> str:
        """Explicit transparency label describing active AI execution mode."""
        if self.is_gemini_configured:
            return "gemini_api"
        return "deterministic_fallback"

    @property
    def cors_origin_list(self) -> list[str]:
        """Parsed list of allowed CORS origins."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings instance."""
    return Settings()
