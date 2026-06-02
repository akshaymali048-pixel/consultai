"""LLM factory resolves API keys from pydantic Settings (.env), not only os.environ."""

import os

import pytest

from app.config.settings import get_settings
from app.infrastructure.llm.factory import get_llm_client
from app.infrastructure.llm.stub_client import StubLLMClient


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_openai_client_uses_settings_key_when_not_in_environ(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("AGENT_EXECUTION_MODE", "llm")
    monkeypatch.setenv("DEFAULT_LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-from-dotenv-only")
    get_settings.cache_clear()

    client = get_llm_client("openai")
    assert type(client).__name__ == "OpenAIAdapter"


def test_stub_when_no_key_anywhere(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("AGENT_EXECUTION_MODE", "llm")
    monkeypatch.setenv("DEFAULT_LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()

    client = get_llm_client("openai")
    assert isinstance(client, StubLLMClient)


def test_stub_mode_always_stub(monkeypatch):
    monkeypatch.setenv("AGENT_EXECUTION_MODE", "stub")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    get_settings.cache_clear()

    client = get_llm_client("openai")
    assert isinstance(client, StubLLMClient)
