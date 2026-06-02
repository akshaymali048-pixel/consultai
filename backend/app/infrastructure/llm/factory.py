"""
CONSULTAI LLM Client Factory
============================
Purpose: Configuration-driven LLM provider selection.
Why it exists: Single entry point for agents and execution engine.
Dependencies: settings, provider adapters.
Future extension: LLMRouter by agent_type and complexity tier.
"""

import os

from pydantic import SecretStr

from app.config.logging import get_logger
from app.config.settings import get_settings
from app.infrastructure.llm.client import LLMClient
from app.infrastructure.llm.stub_client import StubLLMClient

logger = get_logger(__name__)


def _resolve_api_key(secret: SecretStr | None, env_var: str) -> str | None:
    """Prefer Settings (.env via pydantic-settings); fall back to os.environ."""
    if secret is not None:
        value = secret.get_secret_value()
        if value:
            return value
    env_value = os.environ.get(env_var)
    return env_value if env_value else None


def get_llm_client(provider: str | None = None) -> LLMClient:
    """Resolve LLM client for provider; falls back to stub when keys missing."""
    settings = get_settings()
    if settings.agent_execution_mode == "stub":
        return StubLLMClient()

    selected = (provider or settings.default_llm_provider).lower()

    if selected == "openai" and _resolve_api_key(settings.openai_api_key, "OPENAI_API_KEY"):
        from app.infrastructure.llm.openai_adapter import OpenAIAdapter

        return OpenAIAdapter()
    if selected == "anthropic" and _resolve_api_key(settings.anthropic_api_key, "ANTHROPIC_API_KEY"):
        from app.infrastructure.llm.anthropic_adapter import AnthropicAdapter

        return AnthropicAdapter()
    if selected == "google" and _resolve_api_key(settings.google_api_key, "GOOGLE_API_KEY"):
        from app.infrastructure.llm.gemini_adapter import GeminiAdapter

        return GeminiAdapter()

    reason = "missing_api_key"
    if selected not in ("openai", "anthropic", "google"):
        reason = f"unknown_provider_{selected}"
    logger.warning("llm_client_fallback_stub", provider=selected, reason=reason)
    return StubLLMClient()
