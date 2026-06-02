"""
CONSULTAI Run API Schemas
=========================
Purpose: HTTP contracts for consultation runs and executions.
Why it exists: Documents run lifecycle API for frontend and integrators.
Dependencies: pydantic.
Future extension: Agent filter config; retry-specific requests.
"""

from pydantic import BaseModel, Field


class RunStartRequest(BaseModel):
    config: dict = Field(default_factory=dict)


class ExecutionResponse(BaseModel):
    id: str
    agent_type: str
    sequence_order: int
    status: str
    retry_count: int
    error_message: str | None = None
    started_at: str | None = None
    completed_at: str | None = None


class RunResponse(BaseModel):
    id: str
    project_id: str
    version: int
    status: str
    graph_version: str
    phase: int
    config: dict
    error_summary: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    created_at: str
    executions: list[ExecutionResponse] | None = None
