"""
Sprint 3 discovery pipeline integration tests (Planner, BA, Architect).
Uses LLM mode with StubLLMClient when API keys are absent; optional live tests with @pytest.mark.llm.
"""

import os
from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.agents.checkpointing import get_checkpointer
from app.agents.engine.execution_engine import ConsultationExecutionEngine
from app.agents.evaluation.quality import (
    evaluate_architect_output,
    evaluate_ba_output,
    evaluate_planner_output,
)
from app.agents.graph.phase2_discovery_graph import build_phase2_discovery_graph
from app.application.auth.service import AuthService
from app.application.projects.service import ProjectService
from app.application.runs.service import RunService
from app.application.usage.service import UsageService
from app.domain.enums import GRAPH_VERSION_DISCOVERY, AgentType, ArtifactType, RunStatus
from app.infrastructure.jobs.job_repository import JobRepository
from app.infrastructure.persistence.models import AgentArtifactModel, AgentExecutionModel, LLMUsageModel

from app.agents.evaluation.demo_scenarios import DEMO_SCENARIOS

# Five primary CI scenarios (full set: DEMO_SCENARIOS / docs/DEMO_SCENARIOS.md)
DISCOVERY_SCENARIOS = DEMO_SCENARIOS[:5]


def _run_discovery_pipeline(db, scenario: dict, *, execution_mode: str = "llm"):
    from app.config.settings import get_settings

    get_settings.cache_clear()
    os.environ["AGENT_EXECUTION_MODE"] = execution_mode
    os.environ["GRAPH_VERSION"] = GRAPH_VERSION_DISCOVERY
    get_settings.cache_clear()

    auth = AuthService(db).register(
        f"{scenario['id']}@discovery.test",
        "password123",
        "Discovery Tester",
    )
    user_id = UUID(auth["user"]["id"])
    workspace_id = UUID(auth["workspace"]["id"])
    project = ProjectService(db).create_project(
        workspace_id,
        user_id,
        scenario["title"],
        scenario["product_idea"],
    )
    run = RunService(db).start_run(UUID(project["id"]), user_id, config={"run_id": "test-run"})
    assert run["graph_version"] == GRAPH_VERSION_DISCOVERY

    job = JobRepository(db).claim_next()
    ConsultationExecutionEngine(db).execute(UUID(run["id"]), job=job)
    db.commit()
    return UUID(run["id"]), user_id, workspace_id


def _artifact_types(db, run_id: UUID) -> set[str]:
    rows = db.execute(
        select(AgentArtifactModel.artifact_type).join(AgentExecutionModel).where(
            AgentExecutionModel.run_id == run_id
        )
    ).all()
    return {r[0].value for r in rows}


@pytest.fixture()
def llm_discovery_mode(monkeypatch):
    monkeypatch.setenv("AGENT_EXECUTION_MODE", "llm")
    monkeypatch.setenv("GRAPH_VERSION", GRAPH_VERSION_DISCOVERY)
    from app.config.settings import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.parametrize("scenario", DISCOVERY_SCENARIOS)
def test_discovery_pipeline_schema_artifacts_usage(db_engine, llm_discovery_mode, scenario):
    db = sessionmaker(bind=db_engine)()
    run_id, user_id, _ = _run_discovery_pipeline(db, scenario)

    final = RunService(db).get_run(run_id, user_id)
    assert final["status"] in (RunStatus.COMPLETED.value, RunStatus.PARTIAL.value)
    assert len(final["executions"]) == 3
    assert all(e["status"] == "completed" for e in final["executions"])

    types = _artifact_types(db, run_id)
    assert ArtifactType.CONSULTATION_PLAN.value in types
    assert ArtifactType.BRD.value in types
    assert ArtifactType.ARCHITECTURE_DOC.value in types
    assert ArtifactType.CONSULTATION_PACKAGE.value in types

    usage = UsageService(db).get_run_usage(run_id)
    assert len(usage["agents"]) == 3
    assert usage["total_tokens"] >= 0

    db.close()


@pytest.mark.parametrize("scenario", DISCOVERY_SCENARIOS)
def test_discovery_output_quality_checks(db_engine, llm_discovery_mode, scenario):
    db = sessionmaker(bind=db_engine)()
    run_id, user_id, _ = _run_discovery_pipeline(db, scenario)
    executions = list(
        db.scalars(select(AgentExecutionModel).where(AgentExecutionModel.run_id == run_id)).all()
    )
    by_agent = {ex.agent_type: ex for ex in executions}
    planner_out = by_agent[AgentType.PLANNER].output_payload or {}
    ba_out = by_agent[AgentType.BUSINESS_ANALYST].output_payload or {}
    arch_out = by_agent[AgentType.SYSTEM_ARCHITECT].output_payload or {}

    assert not evaluate_planner_output(planner_out), evaluate_planner_output(planner_out)
    assert not evaluate_ba_output(ba_out, planner_out), evaluate_ba_output(ba_out, planner_out)
    assert not evaluate_architect_output(arch_out, ba_out), evaluate_architect_output(arch_out, ba_out)
    db.close()


def test_discovery_artifacts_versioned_and_recoverable(db_engine, llm_discovery_mode):
    db = sessionmaker(bind=db_engine)()
    scenario = DISCOVERY_SCENARIOS[0]
    run_id, _, _ = _run_discovery_pipeline(db, scenario)

    arts = db.scalars(
        select(AgentArtifactModel)
        .join(AgentExecutionModel)
        .where(AgentExecutionModel.run_id == run_id)
    ).all()
    assert len(arts) >= 5
    for art in arts:
        assert art.version >= 1
        assert art.content_markdown
        assert len(art.content_markdown) > 20

    pkg = db.scalar(
        select(AgentArtifactModel)
        .join(AgentExecutionModel)
        .where(
            AgentExecutionModel.run_id == run_id,
            AgentArtifactModel.artifact_type == ArtifactType.CONSULTATION_PACKAGE,
        )
    )
    assert pkg is not None
    assert pkg.structured_data.get("manifest")
    db.close()


def test_discovery_checkpoint_thread_persists(db_engine, llm_discovery_mode):
    db = sessionmaker(bind=db_engine)()
    scenario = DISCOVERY_SCENARIOS[1]
    run_id, _, _ = _run_discovery_pipeline(db, scenario)

    config = {"configurable": {"thread_id": str(run_id)}}
    checkpointer = get_checkpointer()
    handlers = {"ingest": lambda s: {}, "finalize_discovery": lambda s: {}}
    for at in (AgentType.PLANNER, AgentType.BUSINESS_ANALYST, AgentType.SYSTEM_ARCHITECT):
        handlers[at.value] = lambda s: {}
    graph = build_phase2_discovery_graph(handlers).compile(checkpointer=checkpointer)
    state = graph.get_state(config)
    assert state.values
    assert state.values.get("planner_output") or state.values.get("ba_output")
    db.close()


def test_discovery_cost_tracking_per_agent(db_engine, llm_discovery_mode):
    db = sessionmaker(bind=db_engine)()
    run_id, _, workspace_id = _run_discovery_pipeline(db, DISCOVERY_SCENARIOS[2])

    rows = list(db.scalars(select(LLMUsageModel).where(LLMUsageModel.run_id == run_id)).all())
    assert len(rows) == 3
    agents = {r.agent_type for r in rows}
    assert agents == {
        AgentType.PLANNER,
        AgentType.BUSINESS_ANALYST,
        AgentType.SYSTEM_ARCHITECT,
    }
    assert all(r.workspace_id == workspace_id for r in rows)
    db.close()


@pytest.mark.llm
@pytest.mark.skipif(not os.environ.get("GOOGLE_API_KEY"), reason="GOOGLE_API_KEY not set")
def test_food_delivery_live_llm(db_engine, llm_discovery_mode):
    """Optional: real Gemini/OpenAI call for manual quality validation."""
    db = sessionmaker(bind=db_engine)()
    run_id, user_id, _ = _run_discovery_pipeline(db, DISCOVERY_SCENARIOS[0], execution_mode="llm")
    final = RunService(db).get_run(run_id, user_id)
    assert final["status"] == RunStatus.COMPLETED.value
    usage = UsageService(db).get_run_usage(run_id)
    assert int(usage["total_tokens"]) > 0
    db.close()
