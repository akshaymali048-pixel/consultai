"""
CONSULTAI Anthropic Adapter
===========================
Purpose: Anthropic Messages API with normalized usage.
Why it exists: Phase 2 provider abstraction.
Dependencies: anthropic SDK.
Future extension: Prompt caching.
"""

import time

from app.domain.usage import UsageRecord
from app.infrastructure.llm.client import (
    LLMAuthError,
    LLMInvalidRequestError,
    LLMProviderError,
    LLMRateLimitError,
    LLMRequest,
    LLMResponse,
    LLMTimeoutError,
)


class AnthropicAdapter:
    provider = "anthropic"

    def __init__(self) -> None:
        import os

        import anthropic

        from app.config.settings import get_settings

        settings = get_settings()
        api_key = (
            settings.anthropic_api_key.get_secret_value()
            if settings.anthropic_api_key
            else os.environ.get("ANTHROPIC_API_KEY")
        )
        self._client = anthropic.Anthropic(api_key=api_key)
        self._default_model = settings.anthropic_model

    def complete(self, request: LLMRequest) -> LLMResponse:
        started = time.perf_counter()
        model = request.model or self._default_model
        try:
            message = self._client.messages.create(
                model=model,
                max_tokens=request.max_output_tokens,
                temperature=request.temperature,
                system=request.system_prompt,
                messages=[{"role": "user", "content": request.user_prompt}],
            )
        except Exception as exc:
            raise _map_anthropic_error(exc) from exc

        text_blocks = [b.text for b in message.content if hasattr(b, "text")]
        content = "".join(text_blocks)
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        usage = UsageRecord(
            provider="anthropic",
            model_name=model,
            prompt_tokens=message.usage.input_tokens,
            completion_tokens=message.usage.output_tokens,
            execution_time_ms=elapsed_ms,
            metadata={"message_id": message.id},
        )
        return LLMResponse(
            content=content,
            usage=usage,
            provider="anthropic",
            model_name=model,
            latency_ms=elapsed_ms,
        )


def _map_anthropic_error(exc: Exception) -> Exception:
    name = type(exc).__name__
    if "RateLimit" in name:
        return LLMRateLimitError(str(exc))
    if "Timeout" in name:
        return LLMTimeoutError(str(exc))
    if "Authentication" in name:
        return LLMAuthError(str(exc))
    if "BadRequest" in name:
        return LLMInvalidRequestError(str(exc))
    return LLMProviderError(str(exc))
