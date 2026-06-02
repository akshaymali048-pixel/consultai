"""
CONSULTAI LangGraph State Model
===============================
Purpose: Typed state passed between graph nodes during a consultation run.
Why it exists: LangGraph requires a consistent state shape for checkpointing.
Dependencies: typing.TypedDict, langgraph messages annotation.
Future extension: Phase 2 fields for backend/frontend/qa/pm outputs.
"""

from typing import Annotated, Any, TypedDict

from langgraph.graph.message import add_messages


class ConsultationState(TypedDict, total=False):
    """Shared state for Phase 1 consultation graph."""

    run_id: str
    project_id: str
    workspace_id: str
    product_idea: str
    title: str
    phase: int
    graph_version: str

    planner_output: dict[str, Any] | None
    ba_output: dict[str, Any] | None
    architect_output: dict[str, Any] | None
    backend_output: dict[str, Any] | None
    frontend_output: dict[str, Any] | None
    qa_output: dict[str, Any] | None
    pm_output: dict[str, Any] | None
    cto_output: dict[str, Any] | None

    errors: list[dict[str, Any]]
    current_agent: str | None
    messages: Annotated[list, add_messages]
