"""
CONSULTAI Application Settings
==============================
Purpose: Load and validate environment configuration via Pydantic Settings.
Why it exists: Type-safe config prevents runtime misconfiguration in multi-env deploys.
Dependencies: pydantic-settings, os.environ / .env file.
Future extension: AWS Secrets Manager; per-tenant LLM budget overrides.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, RedisDsn, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_WEAK_JWT_SECRETS = frozenset(
    {
        "change-me-in-production",
        "change-me-in-production-use-openssl-rand-hex-32",
    }
)


class Settings(BaseSettings):
    """Application-wide configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    environment: Literal["local", "staging", "production"] = "local"
    log_level: str = "INFO"

    api_host: str = "0.0.0.0"
    api_port: int = 8000

    database_url: str = Field(
        default="postgresql+psycopg://consultai:consultai_dev_password@localhost:5432/consultai"
    )
    redis_url: RedisDsn = Field(default="redis://localhost:6379/0")

    jwt_secret_key: SecretStr = Field(default=SecretStr("change-me-in-production"))
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7

    chroma_host: str = "localhost"
    chroma_port: int = 8001

    graph_phase: int = 2
    graph_version: str = "v2-phase2-discovery"
    agent_execution_mode: Literal["stub", "llm"] = "stub"

    default_llm_provider: Literal["openai", "anthropic", "google", "stub"] = "google"
    openai_api_key: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None
    google_api_key: SecretStr | None = None
    openai_model: str = "gpt-4o"
    anthropic_model: str = "claude-sonnet-4-20250514"
    google_model: str = "gemini-2.0-flash"
    llm_timeout_seconds: int = 120

    worker_poll_interval_seconds: int = 2
    worker_id: str = "worker-1"
    run_events_channel_prefix: str = "consultai:runs:events:"

    job_visibility_timeout_seconds: int = 600
    job_max_attempts: int = 5
    agent_retry_backoff_seconds: list[int] = Field(default_factory=lambda: [0, 2, 4])

    checkpointing_enabled: bool = True
    usage_tracking_enabled: bool = True

    prompt_templates_dir: str | None = None

    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:3002",
        ]
    )

    @property
    def expose_openapi(self) -> bool:
        """Hide Swagger in production deployments."""
        return self.environment != "production"

    @model_validator(mode="after")
    def validate_production_config(self) -> "Settings":
        if self.environment != "production":
            return self

        secret = self.jwt_secret_key.get_secret_value()
        if secret in _WEAK_JWT_SECRETS or len(secret) < 32:
            raise ValueError(
                "JWT_SECRET_KEY must be a unique value of at least 32 characters in production"
            )

        if self.agent_execution_mode == "stub":
            raise ValueError("AGENT_EXECUTION_MODE=stub is not allowed when ENVIRONMENT=production")

        if self.agent_execution_mode == "llm":
            key_by_provider = {
                "openai": self.openai_api_key,
                "anthropic": self.anthropic_api_key,
                "google": self.google_api_key,
            }
            required = key_by_provider.get(self.default_llm_provider)
            if required is None or not required.get_secret_value().strip():
                raise ValueError(
                    f"API key for DEFAULT_LLM_PROVIDER={self.default_llm_provider!r} "
                    "is required in production when AGENT_EXECUTION_MODE=llm"
                )

        return self


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton for dependency injection."""
    return Settings()
