import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "API Monitoring Platform"
    API_V1_STR: str = "/api/v1"

    # Security
    JWT_SECRET: str = os.getenv("JWT_SECRET", "super-secret-jwt-key-api-monitoring-2026")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./monitoring.db")

    # Polling Engine
    DEFAULT_POLL_INTERVAL_SECONDS: int = int(os.getenv("DEFAULT_POLL_INTERVAL_SECONDS", "60"))
    POLLER_CONCURRENCY_LIMIT: int = int(os.getenv("POLLER_CONCURRENCY_LIMIT", "25"))
    DEGRADED_LATENCY_THRESHOLD_MS: float = float(os.getenv("DEGRADED_LATENCY_THRESHOLD_MS", "1000.0"))
    ENABLE_BACKGROUND_POLLER: bool = os.getenv("ENABLE_BACKGROUND_POLLER", "true").lower() in ("true", "1", "yes")

    class Config:
        case_sensitive = True
        env_file = ".env"

settings = Settings()
