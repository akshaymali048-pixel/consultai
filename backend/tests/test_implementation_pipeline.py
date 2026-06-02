"""
Sprint 4B — implementation graph stub pipeline tests.
"""

from uuid import UUID

from app.agents.artifacts.builders import IMPLEMENTATION_SPECIALIST_ARTIFACT_TYPES
from app.agents.engine.execution_engine import ConsultationExecutionEngine, IMPLEMENTATION_PACKAGE_SECTIONS
from app.agents.evaluation.openai_scoring import (
    agent_average,
    score_backend_categories,
    score_frontend_categories,
    score_qa_categories,
)
from app.agents.implementations.stub_phase2_agents import (
    StubBackendLeadAgent,
    StubFrontendLeadAgent,
    StubQALeadAgent,
)
from app.agents.interfaces.base_agent import AgentContext
from app.application.auth.service import AuthService
from app.application.projects.service import ProjectService
from app.application.runs.service import RunService
from app.domain.enums import GRAPH_VERSION_IMPLEMENTATION, AgentType, RunStatus
from app.infrastructure.jobs.job_repository import JobRepository


def test_implementation_run_seeds_eight_executions(db_engine, monkeypatch):
    monkeypatch.setenv("GRAPH_VERSION", GRAPH_VERSION_IMPLEMENTATION)
    from app.config.settings import get_settings

    get_settings.cache_clear()
    from sqlalchemy import select
    from sqlalchemy.orm import sessionmaker

    from app.infrastructure.persistence.models import AgentExecutionModel

    db = sessionmaker(bind=db_engine)()
    auth = AuthService(db).register("impl-seed@test.com", "password123", "Impl")
    user_id = UUID(auth["user"]["id"])
    workspace_id = UUID(auth["workspace"]["id"])
    project = ProjectService(db).create_project(
        workspace_id,
        user_id,
        "Impl App",
        "A sufficiently long product idea for implementation graph seeding validation.",
    )
    run = RunService(db).start_run(UUID(project["id"]), user_id)
    assert run["graph_version"] == GRAPH_VERSION_IMPLEMENTATION
    executions = db.scalars(
        select(AgentExecutionModel).where(AgentExecutionModel.run_id == UUID(run["id"]))
    ).all()
    assert len(executions) == 8
    types = {e.agent_type for e in executions}
    assert AgentType.PROJECT_MANAGER in types
    assert AgentType.CTO_REVIEW in types
    db.close()


def test_implementation_stub_pipeline_completes(db_engine, monkeypatch):
    monkeypatch.setenv("GRAPH_VERSION", GRAPH_VERSION_IMPLEMENTATION)
    monkeypatch.setenv("AGENT_EXECUTION_MODE", "stub")
    from app.config.settings import get_settings

    get_settings.cache_clear()
    from sqlalchemy.orm import sessionmaker

    from sqlalchemy import select
    from sqlalchemy.orm import sessionmaker

    from app.infrastructure.persistence.models import AgentArtifactModel, AgentExecutionModel

    db = sessionmaker(bind=db_engine)()
    auth = AuthService(db).register("impl-run@test.com", "password123", "Impl Run")
    user_id = UUID(auth["user"]["id"])
    workspace_id = UUID(auth["workspace"]["id"])
    project = ProjectService(db).create_project(
        workspace_id,
        user_id,
        "Civil Estimation Stub",
        "Construction estimation SaaS with BoQ import and SOC2 security requirements for testing.",
    )
    run = RunService(db).start_run(UUID(project["id"]), user_id)
    run_id = UUID(run["id"])
    job = JobRepository(db).claim_next()
    ConsultationExecutionEngine(db).execute(run_id, job=job)
    db.commit()
    final = RunService(db).get_run(run_id, user_id)
    assert final["status"] in (RunStatus.COMPLETED.value, RunStatus.PARTIAL.value)

    arts = db.scalars(
        select(AgentArtifactModel)
        .join(AgentExecutionModel)
        .where(AgentExecutionModel.run_id == run_id)
    ).all()
    found = {a.artifact_type for a in arts}
    assert set(IMPLEMENTATION_PACKAGE_SECTIONS).issubset(found)
    assert IMPLEMENTATION_SPECIALIST_ARTIFACT_TYPES.issubset(found)
    db.close()


def test_specialist_stub_scores_at_least_four():
    ctx = AgentContext(
        run_id="r1",
        project_id="p1",
        workspace_id="w1",
        product_idea=CIVIL_IDEA,
        title="Civil Estimation",
    )
    ba = {"user_stories": [{"id": f"US-00{i}", "priority": "high", "acceptance_criteria": ["ok"]} for i in range(1, 7)]}
    arch = {"services": [{"name": "api-gateway"}, {"name": "estimation-service"}]}
    be = StubBackendLeadAgent().execute(ctx).output
    fe = StubFrontendLeadAgent().execute(ctx).output
    qa = StubQALeadAgent().execute(ctx).output
    kw = ["construction", "estimation", "boq"]
    assert agent_average(score_backend_categories(be, ba=ba, architect=arch, product_idea=CIVIL_IDEA, domain_keywords=kw)) >= 4.0
    assert agent_average(score_frontend_categories(fe, ba=ba, product_idea=CIVIL_IDEA, domain_keywords=kw)) >= 4.0
    assert agent_average(score_qa_categories(qa, ba=ba, product_idea=CIVIL_IDEA, domain_keywords=kw)) >= 4.0


CIVIL_IDEA = (
    "Civil construction estimation SaaS with BoQ import, rate libraries, SOC2 security, and tenant isolation."
)
