"""
CONSULTAI Agent Stub Tests
==========================
Purpose: Validate stub agents produce schema-compliant outputs.
Why it exists: Agent contracts must be stable before LLM integration.
Dependencies: stub agent implementations.
Future extension: Golden-file comparisons; mocked LLM integration tests.
"""

from app.agents.implementations.stub_agents import (
    StubBusinessAnalystAgent,
    StubCTOReviewAgent,
    StubSystemArchitectAgent,
)
from app.agents.interfaces.base_agent import AgentContext


def test_stub_business_analyst_output():
    agent = StubBusinessAnalystAgent()
    ctx = AgentContext(
        run_id="r1",
        project_id="p1",
        workspace_id="w1",
        product_idea="AI food delivery for students",
        title="CampusEats",
    )
    result = agent.execute(ctx)
    validated = agent.validate_output(result.output)
    assert validated.brd_summary
    assert len(validated.user_stories) >= 1
    assert len(result.artifacts) >= 2


def test_stub_architect_consumes_upstream():
    ba = StubBusinessAnalystAgent().execute(
        AgentContext(
            run_id="r1",
            project_id="p1",
            workspace_id="w1",
            product_idea="idea",
            title="App",
        )
    )
    arch = StubSystemArchitectAgent()
    ctx = AgentContext(
        run_id="r1",
        project_id="p1",
        workspace_id="w1",
        product_idea="idea",
        title="App",
        upstream_outputs={"business_analyst": ba.output},
    )
    result = arch.execute(ctx)
    assert result.output["tech_stack"]
