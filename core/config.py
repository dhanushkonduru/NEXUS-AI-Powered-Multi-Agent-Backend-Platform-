"""
NEXUS Configuration — Environment-driven settings via pydantic-settings.

All configuration is loaded from environment variables (or .env file).
Secrets like API keys are never hardcoded.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application-wide configuration, validated at startup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="NEXUS_",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────
    app_name: str = "NEXUS"
    app_version: str = "0.1.0"
    debug: bool = False
    environment: Literal["development", "staging", "production"] = "development"
    log_level: str = "INFO"

    # ── API Server ───────────────────────────────────────────
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 1
    cors_origins: list[str] = Field(default=["http://localhost:3000"])

    # ── PostgreSQL ───────────────────────────────────────────
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "nexus"
    postgres_password: str = "nexus_secret"
    postgres_db: str = "nexus"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_url(self) -> str:
        """Async PostgreSQL DSN for SQLAlchemy."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_url_sync(self) -> str:
        """Sync PostgreSQL DSN (used by Alembic migrations)."""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    # ── Redis ────────────────────────────────────────────────
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: str | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def redis_url(self) -> str:
        """Redis connection string."""
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"

    # ── Celery ───────────────────────────────────────────────
    celery_broker_url: str | None = None  # Falls back to redis_url
    celery_result_backend: str | None = None  # Falls back to redis_url

    @computed_field  # type: ignore[prop-decorator]
    @property
    def celery_broker(self) -> str:
        return self.celery_broker_url or self.redis_url

    @computed_field  # type: ignore[prop-decorator]
    @property
    def celery_backend(self) -> str:
        return self.celery_result_backend or self.redis_url

    # ── LLM Providers ────────────────────────────────────────
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"
    openai_temperature: float = 0.3

    # ── Search Tools ─────────────────────────────────────────
    tavily_api_key: str = ""

    # ── Security ─────────────────────────────────────────────
    secret_key: str = "CHANGE-ME-IN-PRODUCTION-32-chars-min"
    api_key_header: str = "X-API-Key"
    access_token_expire_minutes: int = 60 * 24  # 24 hours

    # ── Notion Integration ───────────────────────────────────
    notion_api_key: str = ""
    notion_database_id: str = ""

    # ── Cost Budgets ─────────────────────────────────────────
    daily_cost_budget_usd: float = 10.0
    monthly_cost_budget_usd: float = 200.0

    # ── Agent Defaults ───────────────────────────────────────
    agent_default_timeout_seconds: int = 120
    agent_max_retries: int = 3
    agent_retry_base_delay: float = 1.0  # seconds, used for exponential backoff


@lru_cache
def get_settings() -> Settings:
    """Singleton settings instance — cached after first call."""
    return Settings()
