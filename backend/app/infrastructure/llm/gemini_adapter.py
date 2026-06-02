"""
CONSULTAI Google Gemini Adapter
===============================
Purpose: Gemini generate_content with normalized usage.
Why it exists: Phase 2 default cost-efficient provider option.
Dependencies: google-generativeai.
Future extension: Gemini structured JSON mode.
"""

import time

from app.domain.usage import UsageRecord
from app.infrastructure.llm.client import LLMProviderError, LLMRequest, LLMResponse


class GeminiAdapter:
    provider = "google"

    def __init__(self) -> None:
        import os

        import google.generativeai as genai

        from app.config.settings import get_settings

        settings = get_settings()
        api_key = (
            settings.google_api_key.get_secret_value()
            if settings.google_api_key
            else os.environ.get("GOOGLE_API_KEY")
        )
        genai.configure(api_key=api_key)
        self._default_model = settings.google_model
        self._genai = genai

    def complete(self, request: LLMRequest) -> LLMResponse:
        started = time.perf_counter()
        model_name = request.model or self._default_model
        try:
            model = self._genai.GenerativeModel(
                model_name,
                system_instruction=request.system_prompt,
            )
            response = model.generate_content(
                request.user_prompt,
                generation_config={
                    "temperature": request.temperature,
                    "max_output_tokens": request.max_output_tokens,
                },
            )
        except Exception as exc:
            raise LLMProviderError(str(exc)) from exc

        content = response.text or ""
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        meta = getattr(response, "usage_metadata", None)
        prompt_tokens = getattr(meta, "prompt_token_count", 0) if meta else 0
        completion_tokens = getattr(meta, "candidates_token_count", 0) if meta else 0
        usage = UsageRecord(
            provider="google",
            model_name=model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            execution_time_ms=elapsed_ms,
        )
        return LLMResponse(
            content=content,
            usage=usage,
            provider="google",
            model_name=model_name,
            latency_ms=elapsed_ms,
        )
