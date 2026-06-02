"""OpenAI adapter request shaping."""

from app.infrastructure.llm.openai_adapter import _openai_temperature_kwargs


def test_gpt5_omits_temperature():
    assert _openai_temperature_kwargs("gpt-5-mini", 0.2) == {}


def test_gpt4o_includes_temperature():
    assert _openai_temperature_kwargs("gpt-4o-mini", 0.2) == {"temperature": 0.2}


def test_o_series_omits_temperature():
    assert _openai_temperature_kwargs("o1-preview", 0.2) == {}
