"""
CONSULTAI Phase 1 LangGraph Definition
======================================
Purpose: Define BA → Architect → CTO graph topology and node wrappers.
Why it exists: LangGraph manages execution order and future checkpointing.
Dependencies: langgraph, ConsultationState, agent registry.
Future extension: Conditional edges; parallel Phase 2 branches; Postgres checkpointer.
"""

from typing import Any

from langgraph.graph import END, StateGraph

from app.agents.state.consultation_state import ConsultationState
from app.domain.enums import AgentType


def build_phase1_graph(node_handlers: dict[str, Any]) -> StateGraph:
    """
    Build the Phase 1 StateGraph with injected node handlers.

    node_handlers maps node name -> callable(state) -> partial state update.
    """
    graph = StateGraph(ConsultationState)

    graph.add_node("ingest", node_handlers["ingest"])
    graph.add_node(AgentType.BUSINESS_ANALYST.value, node_handlers[AgentType.BUSINESS_ANALYST.value])
    graph.add_node(AgentType.SYSTEM_ARCHITECT.value, node_handlers[AgentType.SYSTEM_ARCHITECT.value])
    graph.add_node(AgentType.CTO_REVIEW.value, node_handlers[AgentType.CTO_REVIEW.value])
    graph.add_node("finalize", node_handlers["finalize"])

    graph.set_entry_point("ingest")
    graph.add_edge("ingest", AgentType.BUSINESS_ANALYST.value)
    graph.add_edge(AgentType.BUSINESS_ANALYST.value, AgentType.SYSTEM_ARCHITECT.value)
    graph.add_edge(AgentType.SYSTEM_ARCHITECT.value, AgentType.CTO_REVIEW.value)
    graph.add_edge(AgentType.CTO_REVIEW.value, "finalize")
    graph.add_edge("finalize", END)

    return graph
