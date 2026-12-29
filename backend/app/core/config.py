import secrets
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "API Pulse"
    VERSION: str = "2.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = Field(default="development")

    # Security
    JWT_SECRET: str = Field(default="")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    ALLOW_PRIVATE_MONITORING_URLS: bool = False  # Strict SSRF protection enabled by default
    RATE_LIMIT_AUTH_PER_MINUTE: int = 20
    RATE_LIMIT_API_PER_MINUTE: int = 120

    # CORS
    CORS_ORIGINS: list[str] = Field(
        default=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:5173"]
    )

    # Database
    DATABASE_URL: str = Field(default="sqlite+aiosqlite:///./monitoring.db")
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 1800

    # Polling Engine
    DEFAULT_POLL_INTERVAL_SECONDS: int = 60
    POLLER_SCHEDULER_TICK_SECONDS: float = 1.0
    POLLER_CONCURRENCY_LIMIT: int = 50
    DEGRADED_LATENCY_THRESHOLD_MS: float = 1000.0
    ENABLE_BACKGROUND_POLLER: bool = True
    GRACEFUL_SHUTDOWN_TIMEOUT_SECONDS: float = 10.0
    DATA_RETENTION_DAYS: int = 30

    # Notifications / SMTP
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "alerts@apipulse.local"
    SMTP_USE_TLS: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                import json
                return json.loads(v)
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @field_validator("JWT_SECRET", mode="after")
    @classmethod
    def ensure_jwt_secret(cls, v: str, info) -> str:
        env = info.data.get("ENVIRONMENT", "development").lower()
        if not v or v in {
            "super-secret-jwt-key-api-monitoring-2026",
            "production-ready-secret-key-2026",
            "production-secret-jwt-key-change-in-prod-2026",
            "changeme",
        }:
            if env == "production":
                raise ValueError(
                    "JWT_SECRET must be set to a strong, unique secret in production."
                )
            # Ephemeral per-process secret for local development / testing if unset
            return secrets.token_urlsafe(48)
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
