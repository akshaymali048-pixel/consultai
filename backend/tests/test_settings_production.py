"""Production configuration guards."""

import pytest

from app.config.settings import Settings, get_settings


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_production_rejects_weak_jwt(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "change-me-in-production")
    monkeypatch.setenv("AGENT_EXECUTION_MODE", "llm")
    monkeypatch.setenv("DEFAULT_LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings()


def test_production_rejects_stub_mode(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "a" * 32)
    monkeypatch.setenv("AGENT_EXECUTION_MODE", "stub")
    with pytest.raises(ValueError, match="stub"):
        Settings()


def test_production_llm_requires_provider_key(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "a" * 32)
    monkeypatch.setenv("AGENT_EXECUTION_MODE", "llm")
    monkeypatch.setenv("DEFAULT_LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    with pytest.raises(ValueError, match="API key"):
        Settings()


def test_local_allows_defaults():
    settings = Settings()
    assert settings.environment == "local"
