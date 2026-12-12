import secrets
from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(48)


def _normalize_db_url(value: Optional[str]) -> Optional[str]:
    """
    Neon, Render, and Heroku provide 'postgres://' or 'postgresql://' URLs.
    SQLAlchemy 2.0 requires 'postgresql+psycopg2://'.
    """
    if not isinstance(value, str):
        return value
    cleaned = value.strip()
    if not cleaned:
        return None
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg2://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg2://" + cleaned[len("postgresql://") :]
    return cleaned


class Settings(BaseSettings):
    app_name: str = "VoltStock Inventory API"
    app_version: str = "1.0.0"
    environment: str = Field(
        default="development",
        validation_alias=AliasChoices("ENV", "ENVIRONMENT", "environment"),
    )

    # Neon PostgreSQL: pooled DATABASE_URL for runtime, DIRECT_URL for Alembic migrations
    database_url: str = f"sqlite:///{(BASE_DIR / 'voltstock.db').as_posix()}"
    direct_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("DIRECT_URL", "direct_url"),
    )
    db_pool_recycle_seconds: int = 280  # Safe for Neon scale-to-zero idle pause (<5m)
    db_pool_size: int = 5
    db_max_overflow: int = 10

    # JWT & Auth
    secret_key: str = Field(
        default="",
        validation_alias=AliasChoices("JWT_SECRET", "SECRET_KEY", "secret_key"),
    )
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    # Frontend Origin (powers strict CORS + WebAuthn expected_origin)
    frontend_origin: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("FRONTEND_ORIGIN", "frontend_origin"),
    )
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"

    # WebAuthn / Passkeys
    rp_id: str = "localhost"
    rp_name: str = "VoltStock Inventory"
    origin: str = "http://localhost:5173"

    # Local fallback uploads & S3-compatible Neon Object Storage (via boto3)
    upload_dir: str = str(BASE_DIR / "app" / "static" / "uploads")
    max_upload_mb: int = 5
    s3_endpoint_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("S3_ENDPOINT_URL", "NEON_STORAGE_ENDPOINT", "s3_endpoint_url"),
    )
    s3_bucket: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("S3_BUCKET", "NEON_STORAGE_BUCKET", "s3_bucket"),
    )
    s3_access_key_id: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("S3_ACCESS_KEY_ID", "AWS_ACCESS_KEY_ID", "s3_access_key_id"),
    )
    s3_secret_access_key: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("S3_SECRET_ACCESS_KEY", "AWS_SECRET_ACCESS_KEY", "s3_secret_access_key"),
    )
    s3_region: str = Field(
        default="auto",
        validation_alias=AliasChoices("S3_REGION", "AWS_REGION", "s3_region"),
    )
    s3_public_base_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("S3_PUBLIC_BASE_URL", "s3_public_base_url"),
    )

    # Rate Limiting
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
        normalized = _normalize_db_url(value)
        return normalized or f"sqlite:///{(BASE_DIR / 'voltstock.db').as_posix()}"

    @field_validator("direct_url", mode="before")
    @classmethod
    def normalize_direct_url(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_db_url(value)

    @property
    def alembic_database_url(self) -> str:
        """Uses Neon direct (unpooled) connection when DIRECT_URL is provided, else DATABASE_URL."""
        return self.direct_url or self.database_url

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @property
    def is_s3_configured(self) -> bool:
        return bool(
            self.s3_endpoint_url
            and self.s3_bucket
            and self.s3_access_key_id
            and self.s3_secret_access_key
        )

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
        raw_sources: List[str] = []
        if self.frontend_origin and self.frontend_origin.strip():
            raw_sources.extend(self.frontend_origin.split(","))
        elif self.cors_origins:
            raw_sources.extend(self.cors_origins.split(","))

        # If both FRONTEND_ORIGIN and non-default CORS_ORIGINS are provided, include both cleanly
        if self.frontend_origin and self.cors_origins and "localhost:5173" not in self.cors_origins:
            raw_sources.extend(self.cors_origins.split(","))

        seen = set()
        origins: List[str] = []
        for item in raw_sources:
            cleaned = item.strip().rstrip("/")
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                origins.append(cleaned)

        if self.is_production:
            if not origins or any(o == "*" for o in origins):
                raise RuntimeError(
                    "Strict FRONTEND_ORIGIN / CORS_ORIGINS (exact HTTPS origin, no wildcards) must be configured in production."
                )
        return origins

    @property
    def webauthn_origins_list(self) -> List[str]:
        raw = self.frontend_origin if (self.frontend_origin and self.frontend_origin.strip()) else self.origin
        return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
