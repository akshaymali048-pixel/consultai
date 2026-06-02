"""
CONSULTAI Stub LLM Client
=========================
Purpose: Deterministic LLM responses for CI and local dev without API keys.
Why it exists: LLM mode can run full pipeline when keys are absent.
Dependencies: stub agents, json.
Future extension: Fixture files per agent type.
"""

import json
import time

from app.agents.stub_factory import get_stub_agent
from app.agents.interfaces.base_agent import AgentContext
from app.domain.usage import UsageRecord
from app.infrastructure.llm.client import LLMClient, LLMRequest, LLMResponse


class StubLLMClient:
    """Returns JSON from stub agent execute() for the agent named in request metadata."""

    provider = "stub"

    def complete(self, request: LLMRequest) -> LLMResponse:
        started = time.perf_counter()
        agent_type_str = request.metadata.get("agent_type")
        if not agent_type_str:
            raise ValueError("StubLLMClient requires metadata.agent_type")

        from app.domain.enums import AgentType

        agent_type = AgentType(agent_type_str)
        stub = get_stub_agent(agent_type)
        ctx_data = request.metadata.get("agent_context", {})
        ctx = AgentContext.model_validate(ctx_data)
        result = stub.execute(ctx)
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        usage = UsageRecord(
            provider="stub",
            model_name=request.model or "stub-v1",
            prompt_tokens=result.token_usage.get("prompt_tokens", 0) if result.token_usage else 0,
            completion_tokens=result.token_usage.get("completion_tokens", 0) if result.token_usage else 0,
            execution_time_ms=elapsed_ms,
            metadata={"mode": "stub_llm_client"},
        )
        return LLMResponse(
            content=json.dumps(result.output),
            usage=usage,
            provider="stub",
            model_name=usage.model_name,
            latency_ms=elapsed_ms,
        )
