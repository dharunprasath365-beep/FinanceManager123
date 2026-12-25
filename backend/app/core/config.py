"""Environment-driven application configuration.

No secret has a usable default. In production the application refuses to start
unless the security-sensitive values are explicitly provided.
"""

from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Runtime
    environment: str = Field(default="development", pattern="^(development|test|production)$")
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # Database
    database_url: str = (
        "postgresql+psycopg://financemanager:financemanager@localhost:5432/financemanager"
    )
    db_echo: bool = False

    # Web security
    cors_origins: str = "http://localhost:3000"
    cookie_secure: bool = False
    secret_key: str = ""

    # Sessions and brute-force protection
    session_ttl_hours: int = Field(default=12, ge=1, le=168)
    login_max_attempts: int = Field(default=5, ge=1, le=50)
    login_lockout_minutes: int = Field(default=15, ge=1, le=1440)
    api_rate_limit_per_minute: int = Field(default=300, ge=10, le=10000)

    # Authentication providers. Secrets must be configured in the backend only.
    frontend_url: str = "http://localhost:3000"
    admin_bootstrap_secret: str = ""
    admin_recovery_secret: str = ""
    otp_ttl_minutes: int = Field(default=10, ge=1, le=30)
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_starttls: bool = True
    google_client_id: str = ""
    google_client_secret: str = ""
    github_client_id: str = ""
    github_client_secret: str = ""

    # Uploaded identity documents and photographs
    max_upload_mb: int = Field(default=10, ge=1, le=50)

    # Sensitive-data encryption
    data_encryption_key: str = ""
    data_encryption_key_version: int = 1
    data_encryption_keys: str = ""

    # Private object storage
    storage_root: Path = Path("./private-storage")
    storage_backend: str = "local-encrypted"
    s3_bucket: str = ""
    s3_endpoint_url: str = ""
    s3_region: str = ""

    # Local comparison is advisory only; KYC decisions always require human review.
    face_match_provider: str = "local-cpu"
    face_match_model_dir: Path = Path("./models")

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_testing(self) -> bool:
        return self.environment == "test"

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @field_validator("cors_origins")
    @classmethod
    def _validate_origins(cls, value: str) -> str:
        origins = [item.strip() for item in value.split(",") if item.strip()]
        if not origins:
            raise ValueError("CORS_ORIGINS must contain at least one origin")
        return ",".join(origins)

    @field_validator("database_url", mode="before")
    @classmethod
    def _use_psycopg_driver(cls, value: str) -> str:
        if isinstance(value, str):
            for scheme in ("postgres://", "postgresql://"):
                if value.startswith(scheme):
                    return f"postgresql+psycopg://{value[len(scheme):]}"
        return value

    @model_validator(mode="after")
    def _enforce_production_secrets(self) -> Self:
        if self.is_production:
            if len(self.secret_key) < 32:
                raise ValueError("SECRET_KEY must be at least 32 characters in production")
            if not self.data_encryption_key:
                raise ValueError("DATA_ENCRYPTION_KEY is required in production")
            if any(origin.strip() == "*" for origin in self.cors_origins.split(",")):
                raise ValueError("Wildcard CORS origins are forbidden in production")
            if not self.smtp_starttls:
                raise ValueError("SMTP_STARTTLS must be enabled in production")
        return self


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance; tests clear this cache when overriding env vars."""

    return Settings()
