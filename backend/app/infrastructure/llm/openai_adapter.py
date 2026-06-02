"""
CONSULTAI OpenAI Adapter
========================
Purpose: OpenAI Chat Completions with normalized usage metadata.
Why it exists: Phase 2 multi-provider support.
Dependencies: openai SDK (optional at runtime).
Future extension: Structured outputs API.
"""

import time

from app.domain.usage import UsageRecord
from app.infrastructure.llm.client import (
    LLMAuthError,
    LLMClient,
    LLMInvalidRequestError,
    LLMProviderError,
    LLMRateLimitError,
    LLMRequest,
    LLMResponse,
    LLMTimeoutError,
)


def _openai_temperature_kwargs(model: str, temperature: float) -> dict[str, float]:
    """Only legacy gpt-3/gpt-4 chat models accept custom temperature."""
    m = model.lower().strip()
    if m.startswith(("gpt-4", "gpt-3")):
        return {"temperature": temperature}
    return {}


def _is_unsupported_temperature_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "temperature" in msg and "unsupported" in msg


class OpenAIAdapter:
    provider = "openai"

    def __init__(self) -> None:
        import os

        from openai import OpenAI

        from app.config.settings import get_settings

        settings = get_settings()
        api_key = (
            settings.openai_api_key.get_secret_value()
            if settings.openai_api_key
            else os.environ.get("OPENAI_API_KEY")
        )
        self._client = OpenAI(api_key=api_key)
        self._default_model = settings.openai_model

    def _create_completion(self, model: str, kwargs: dict, max_output_tokens: int):
        """Try max_tokens first; newer models (e.g. gpt-5-mini) use max_completion_tokens."""
        work = dict(kwargs)
        for _strip_pass in range(2):
            for param in ("max_tokens", "max_completion_tokens"):
                attempt = {**work, param: max_output_tokens}
                try:
                    return self._client.chat.completions.create(**attempt)
                except Exception as exc:
                    if "temperature" in work and _is_unsupported_temperature_error(exc):
                        work.pop("temperature", None)
                        break
                    err = str(exc).lower()
                    if param == "max_completion_tokens" or (
                        "max_tokens" not in err and "max_completion_tokens" not in err
                    ):
                        raise
            else:
                continue
            continue
        raise LLMProviderError("OpenAI completion failed for token limit parameters")

    def complete(self, request: LLMRequest) -> LLMResponse:
        started = time.perf_counter()
        model = request.model or self._default_model
        try:
            kwargs: dict = {
                "model": model,
                "messages": [
                    {"role": "system", "content": request.system_prompt},
                    {"role": "user", "content": request.user_prompt},
                ],
            }
            kwargs.update(_openai_temperature_kwargs(model, request.temperature))
            if request.response_format == "json":
                kwargs["response_format"] = {"type": "json_object"}
            try:
                response = self._create_completion(model, kwargs, request.max_output_tokens)
            except Exception as exc:
                if "temperature" in kwargs and _is_unsupported_temperature_error(exc):
                    kwargs.pop("temperature")
                    response = self._create_completion(model, kwargs, request.max_output_tokens)
                else:
                    raise
        except Exception as exc:
            raise _map_openai_error(exc) from exc

        choice = response.choices[0].message.content or ""
        usage_meta = response.usage
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        usage = UsageRecord(
            provider="openai",
            model_name=model,
            prompt_tokens=usage_meta.prompt_tokens if usage_meta else 0,
            completion_tokens=usage_meta.completion_tokens if usage_meta else 0,
            execution_time_ms=elapsed_ms,
            metadata={"request_id": getattr(response, "id", None)},
        )
        return LLMResponse(
            content=choice,
            usage=usage,
            provider="openai",
            model_name=model,
            latency_ms=elapsed_ms,
        )


def _map_openai_error(exc: Exception) -> Exception:
    name = type(exc).__name__
    if "RateLimit" in name:
        return LLMRateLimitError(str(exc))
    if "Timeout" in name or "APITimeout" in name:
        return LLMTimeoutError(str(exc))
    if "Authentication" in name:
        return LLMAuthError(str(exc))
    if "BadRequest" in name:
        return LLMInvalidRequestError(str(exc))
    return LLMProviderError(str(exc))
