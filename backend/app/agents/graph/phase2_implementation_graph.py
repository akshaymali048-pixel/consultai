"""
CONSULTAI Phase 2 Implementation Graph (Sprint 4B)
==================================================
Purpose: Discovery agents + parallel implementation specialists (BE, FE, QA).
Dependencies: ConsultationState, AgentType.
"""

from typing import Any

from langgraph.graph import END, StateGraph

from app.agents.state.consultation_state import ConsultationState
from app.domain.enums import AgentType


def build_phase2_implementation_graph(node_handlers: dict[str, Any]) -> StateGraph:
    """Planner → BA → Architect → parallel specialists → finalize."""
    graph = StateGraph(ConsultationState)

    graph.add_node("ingest", node_handlers["ingest"])
    graph.add_node(AgentType.PLANNER.value, node_handlers[AgentType.PLANNER.value])
    graph.add_node(AgentType.BUSINESS_ANALYST.value, node_handlers[AgentType.BUSINESS_ANALYST.value])
    graph.add_node(AgentType.SYSTEM_ARCHITECT.value, node_handlers[AgentType.SYSTEM_ARCHITECT.value])
    graph.add_node("parallel_specialists", node_handlers["parallel_specialists"])
    graph.add_node("join_specialists", node_handlers["join_specialists"])
    graph.add_node(AgentType.PROJECT_MANAGER.value, node_handlers[AgentType.PROJECT_MANAGER.value])
    graph.add_node(AgentType.CTO_REVIEW.value, node_handlers[AgentType.CTO_REVIEW.value])
    graph.add_node("finalize_implementation", node_handlers["finalize_implementation"])

    graph.set_entry_point("ingest")
    graph.add_edge("ingest", AgentType.PLANNER.value)
    graph.add_edge(AgentType.PLANNER.value, AgentType.BUSINESS_ANALYST.value)
    graph.add_edge(AgentType.BUSINESS_ANALYST.value, AgentType.SYSTEM_ARCHITECT.value)
    graph.add_edge(AgentType.SYSTEM_ARCHITECT.value, "parallel_specialists")
    graph.add_edge("parallel_specialists", "join_specialists")
    graph.add_edge("join_specialists", AgentType.PROJECT_MANAGER.value)
    graph.add_edge(AgentType.PROJECT_MANAGER.value, AgentType.CTO_REVIEW.value)
    graph.add_edge(AgentType.CTO_REVIEW.value, "finalize_implementation")
    graph.add_edge("finalize_implementation", END)

    return graph
