"""
CONSULTAI LLM Client Types
==========================
Purpose: Provider-agnostic request/response contracts for Phase 2 LLM calls.
Why it exists: Agents depend on protocol, not vendor SDKs (LLM_PROVIDER_ARCHITECTURE.md).
Dependencies: pydantic, UsageRecord.
Future extension: Streaming LLMStreamResponse; tool call payloads.
"""

from typing import Literal, Protocol

from pydantic import BaseModel, Field

from app.domain.usage import UsageRecord


class LLMRequest(BaseModel):
    system_prompt: str
    user_prompt: str
    model: str | None = None
    temperature: float = 0.2
    max_output_tokens: int = 4096
    response_format: Literal["text", "json"] = "json"
    metadata: dict = Field(default_factory=dict)


class LLMResponse(BaseModel):
    content: str
    usage: UsageRecord
    provider: str
    model_name: str
    latency_ms: int
    raw: dict = Field(default_factory=dict)


class LLMError(Exception):
    """Base LLM error."""


class LLMRateLimitError(LLMError):
    pass


class LLMTimeoutError(LLMError):
    pass


class LLMAuthError(LLMError):
    pass


class LLMInvalidRequestError(LLMError):
    pass


class LLMProviderError(LLMError):
    pass


class LLMClient(Protocol):
    provider: str

    def complete(self, request: LLMRequest) -> LLMResponse: ...
