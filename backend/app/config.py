import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(48)


class Settings(BaseSettings):
    app_name: str = "VoltStock Inventory API"
    app_version: str = "1.0.0"
    environment: str = Field(
        default="development",
        validation_alias=AliasChoices("ENV", "ENVIRONMENT", "environment"),
    )
    database_url: str = f"sqlite:///{(BASE_DIR / 'voltstock.db').as_posix()}"
    secret_key: str = Field(
        default="",
        validation_alias=AliasChoices("JWT_SECRET", "SECRET_KEY", "secret_key"),
    )
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"
    rp_id: str = "localhost"
    rp_name: str = "VoltStock Inventory"
    origin: str = "http://localhost:5173"
    upload_dir: str = str(BASE_DIR / "app" / "static" / "uploads")
    max_upload_mb: int = 5
    login_rate_limit_max: int = 15
    login_rate_limit_window_seconds: int = 60

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """
        Render and Heroku provide 'postgres://' or 'postgresql://' URLs.
        SQLAlchemy 2.0 requires 'postgresql+psycopg2://'.
        """
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if cleaned.startswith("postgres://"):
            return "postgresql+psycopg2://" + cleaned[len("postgres://") :]
        if cleaned.startswith("postgresql://"):
            return "postgresql+psycopg2://" + cleaned[len("postgresql://") :]
        return cleaned

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @property
    def effective_secret_key(self) -> str:
        if self.secret_key and len(self.secret_key.strip()) >= 32:
            return self.secret_key.strip()
        if self.is_production:
            raise RuntimeError(
                "JWT_SECRET (or SECRET_KEY) environment variable (min 32 characters) must be set in production."
            )
        return _EPHEMERAL_DEV_SECRET

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]
        if self.is_production:
            if not origins or any(o == "*" for o in origins):
                raise RuntimeError(
                    "Strict CORS_ORIGINS (exact HTTPS origin(s), no wildcards) must be configured in production."
                )
        return origins

    @property
    def webauthn_origins_list(self) -> List[str]:
        return [o.strip().rstrip("/") for o in self.origin.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
