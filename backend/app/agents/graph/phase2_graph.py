"""
CONSULTAI Phase 2 LangGraph Definition
======================================
Purpose: Eight-agent consulting pipeline with parallel specialist block.
Why it exists: Phase 2 full consultation per AGENT_WORKFLOW_V2.md.
Dependencies: langgraph, ConsultationState, AgentType.
Future extension: Native LangGraph Send() for true parallel checkpoint branches.
"""

from typing import Any

from langgraph.graph import END, StateGraph

from app.agents.state.consultation_state import ConsultationState
from app.domain.enums import AgentType


def build_phase2_graph(node_handlers: dict[str, Any]) -> StateGraph:
    """Build Phase 2 StateGraph with injected node handlers."""
    graph = StateGraph(ConsultationState)

    graph.add_node("ingest", node_handlers["ingest"])
    graph.add_node(AgentType.PLANNER.value, node_handlers[AgentType.PLANNER.value])
    graph.add_node(AgentType.BUSINESS_ANALYST.value, node_handlers[AgentType.BUSINESS_ANALYST.value])
    graph.add_node(AgentType.SYSTEM_ARCHITECT.value, node_handlers[AgentType.SYSTEM_ARCHITECT.value])
    graph.add_node("parallel_specialists", node_handlers["parallel_specialists"])
    graph.add_node("join_specialists", node_handlers["join_specialists"])
    graph.add_node(AgentType.PROJECT_MANAGER.value, node_handlers[AgentType.PROJECT_MANAGER.value])
    graph.add_node(AgentType.CTO_REVIEW.value, node_handlers[AgentType.CTO_REVIEW.value])
    graph.add_node("finalize_package", node_handlers["finalize_package"])

    graph.set_entry_point("ingest")
    graph.add_edge("ingest", AgentType.PLANNER.value)
    graph.add_edge(AgentType.PLANNER.value, AgentType.BUSINESS_ANALYST.value)
    graph.add_edge(AgentType.BUSINESS_ANALYST.value, AgentType.SYSTEM_ARCHITECT.value)
    graph.add_edge(AgentType.SYSTEM_ARCHITECT.value, "parallel_specialists")
    graph.add_edge("parallel_specialists", "join_specialists")
    graph.add_edge("join_specialists", AgentType.PROJECT_MANAGER.value)
    graph.add_edge(AgentType.PROJECT_MANAGER.value, AgentType.CTO_REVIEW.value)
    graph.add_edge(AgentType.CTO_REVIEW.value, "finalize_package")
    graph.add_edge("finalize_package", END)

    return graph
