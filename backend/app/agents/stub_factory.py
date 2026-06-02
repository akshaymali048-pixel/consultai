"""
CONSULTAI Stub Agent Factory
============================
Purpose: Map AgentType to stub implementations without circular imports.
Why it exists: Shared by registry and LLMAgent.
Dependencies: stub agent classes.
Future extension: Plugin registration for custom agents.
"""

from app.agents.implementations.stub_agents import (
    StubBusinessAnalystAgent,
    StubCTOReviewAgent,
    StubSystemArchitectAgent,
)
from app.agents.implementations.stub_phase2_agents import (
    StubBackendLeadAgent,
    StubFrontendLeadAgent,
    StubPlannerAgent,
    StubProjectManagerAgent,
    StubQALeadAgent,
)
from app.agents.interfaces.base_agent import BaseAgent
from app.domain.enums import AgentType


def get_stub_agent(agent_type: AgentType) -> BaseAgent:
    mapping: dict[AgentType, BaseAgent] = {
        AgentType.PLANNER: StubPlannerAgent(),
        AgentType.BUSINESS_ANALYST: StubBusinessAnalystAgent(),
        AgentType.SYSTEM_ARCHITECT: StubSystemArchitectAgent(),
        AgentType.BACKEND_LEAD: StubBackendLeadAgent(),
        AgentType.FRONTEND_LEAD: StubFrontendLeadAgent(),
        AgentType.QA_LEAD: StubQALeadAgent(),
        AgentType.PROJECT_MANAGER: StubProjectManagerAgent(),
        AgentType.CTO_REVIEW: StubCTOReviewAgent(),
    }
    agent = mapping.get(agent_type)
    if not agent:
        raise ValueError(f"No stub agent for {agent_type}")
    return agent
