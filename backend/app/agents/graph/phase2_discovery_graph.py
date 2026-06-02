"""
CONSULTAI Phase 2 Discovery Graph (Sprint 3)
============================================
Purpose: Three-agent LLM pipeline — Planner, BA, System Architect.
Why it exists: Validate output quality before specialist agents.
Dependencies: ConsultationState, AgentType.
Future extension: Rejoin full graph after quality gate passes.
"""

from typing import Any

from langgraph.graph import END, StateGraph

from app.agents.state.consultation_state import ConsultationState
from app.domain.enums import AgentType


def build_phase2_discovery_graph(node_handlers: dict[str, Any]) -> StateGraph:
    """Planner → BA → Architect → finalize discovery package."""
    graph = StateGraph(ConsultationState)

    graph.add_node("ingest", node_handlers["ingest"])
    graph.add_node(AgentType.PLANNER.value, node_handlers[AgentType.PLANNER.value])
    graph.add_node(AgentType.BUSINESS_ANALYST.value, node_handlers[AgentType.BUSINESS_ANALYST.value])
    graph.add_node(AgentType.SYSTEM_ARCHITECT.value, node_handlers[AgentType.SYSTEM_ARCHITECT.value])
    graph.add_node("finalize_discovery", node_handlers["finalize_discovery"])

    graph.set_entry_point("ingest")
    graph.add_edge("ingest", AgentType.PLANNER.value)
    graph.add_edge(AgentType.PLANNER.value, AgentType.BUSINESS_ANALYST.value)
    graph.add_edge(AgentType.BUSINESS_ANALYST.value, AgentType.SYSTEM_ARCHITECT.value)
    graph.add_edge(AgentType.SYSTEM_ARCHITECT.value, "finalize_discovery")
    graph.add_edge("finalize_discovery", END)

    return graph
