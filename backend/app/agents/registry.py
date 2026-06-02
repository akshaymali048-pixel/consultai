"""
CONSULTAI Agent Registry
========================
Purpose: Resolve stub or LLM agent implementations by type and execution mode.
Why it exists: Single factory for execution engine (Phase 2).
Dependencies: stub_factory, LLMAgent.
Future extension: Per-agent model routing.
"""

from app.agents.interfaces.base_agent import BaseAgent
from app.agents.stub_factory import get_stub_agent
from app.domain.enums import AgentType


def get_agent(agent_type: AgentType, mode: str) -> BaseAgent:
    """Return agent implementation for execution mode."""
    if mode == "stub":
        return get_stub_agent(agent_type)
    from app.agents.implementations.llm_agent import LLMAgent

    return LLMAgent(agent_type)
