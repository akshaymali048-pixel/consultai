"""
CONSULTAI Base Agent Interface
==============================
Purpose: Abstract contract all consulting agents must implement.
Why it exists: Stub and LLM executors swap without changing graph or engine code.
Dependencies: pydantic BaseModel, app.domain.enums.AgentType.
Future extension: Streaming callbacks; tool registry; token budget hooks.
"""

from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

from app.domain.enums import AgentType

TOutput = TypeVar("TOutput", bound=BaseModel)


class AgentContext(BaseModel):
    """Input context passed to every agent execution."""

    run_id: str
    project_id: str
    workspace_id: str
    product_idea: str
    title: str
    upstream_outputs: dict[str, Any] = {}
    config: dict[str, Any] = {}


class AgentResult(BaseModel):
    """Normalized result from an agent execution."""

    agent_type: AgentType
    output: dict[str, Any]
    artifacts: list[dict[str, Any]]
    token_usage: dict[str, Any] | None = None


class BaseAgent(ABC, Generic[TOutput]):
    """Abstract base class for consulting agents."""

    agent_type: AgentType
    output_schema: type[TOutput]

    @abstractmethod
    def execute(self, context: AgentContext) -> AgentResult:
        """Run the agent and return structured output plus artifacts."""
        ...

    def validate_output(self, data: dict[str, Any]) -> TOutput:
        """Validate raw dict against the agent output schema."""
        return self.output_schema.model_validate(data)
