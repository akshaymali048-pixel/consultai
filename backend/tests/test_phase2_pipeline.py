"""
Phase 2 pipeline tests: full stub graph, package manifest, artifacts API.
"""

from uuid import UUID

from app.agents.engine.execution_engine import ConsultationExecutionEngine
from app.application.auth.service import AuthService
from app.application.projects.service import ProjectService
from app.application.runs.service import RunService
from app.domain.enums import GRAPH_VERSION_PHASE2, RunStatus
from app.infrastructure.jobs.job_repository import JobRepository


def test_phase2_run_seeds_eight_executions(db_engine, monkeypatch):
    monkeypatch.setenv("GRAPH_VERSION", "v2-phase2-full")
    from app.config.settings import get_settings

    get_settings.cache_clear()
    from sqlalchemy import select
    from sqlalchemy.orm import sessionmaker

    from app.infrastructure.persistence.models import AgentExecutionModel

    db = sessionmaker(bind=db_engine)()
    auth = AuthService(db).register("phase2@test.com", "password123", "Phase2")
    user_id = UUID(auth["user"]["id"])
    workspace_id = UUID(auth["workspace"]["id"])
    project = ProjectService(db).create_project(
        workspace_id,
        user_id,
        "Phase2 App",
        "A sufficiently long product idea for phase two validation here.",
    )
    run = RunService(db).start_run(UUID(project["id"]), user_id)
    assert run["graph_version"] == GRAPH_VERSION_PHASE2
    executions = db.scalars(
        select(AgentExecutionModel).where(AgentExecutionModel.run_id == UUID(run["id"]))
    ).all()
    assert len(executions) == 8
    db.close()


def test_phase2_full_run_produces_package(db_engine, monkeypatch):
    monkeypatch.setenv("GRAPH_VERSION", "v2-phase2-full")
    from app.config.settings import get_settings

    get_settings.cache_clear()
    from sqlalchemy.orm import sessionmaker

    db = sessionmaker(bind=db_engine)()
    auth = AuthService(db).register("pkg@test.com", "password123", "Package")
    user_id = UUID(auth["user"]["id"])
    workspace_id = UUID(auth["workspace"]["id"])
    project = ProjectService(db).create_project(
        workspace_id,
        user_id,
        "Package Test",
        "A sufficiently long product idea for package generation validation.",
    )
    run = RunService(db).start_run(UUID(project["id"]), user_id)
    run_id = UUID(run["id"])
    job = JobRepository(db).claim_next()
    ConsultationExecutionEngine(db).execute(run_id, job=job)
    final = RunService(db).get_run(run_id, user_id)
    assert final["status"] in (RunStatus.COMPLETED.value, RunStatus.PARTIAL.value)
    db.commit()
    db.close()


def test_artifacts_api(client, auth_headers, db_engine, monkeypatch):
    monkeypatch.setenv("GRAPH_VERSION", "v2-phase2-full")
    from app.config.settings import get_settings

    get_settings.cache_clear()
    from sqlalchemy.orm import sessionmaker

    headers, workspace_id = auth_headers
    project = client.post(
        f"/v1/workspaces/{workspace_id}/projects",
        headers=headers,
        json={"title": "API Test", "product_idea": "A sufficiently long product idea for artifacts API testing."},
    )
    assert project.status_code == 201
    project_id = project.json()["id"]
    run = client.post(f"/v1/projects/{project_id}/runs", headers=headers, json={"config": {}})
    assert run.status_code == 202
    run_id = run.json()["id"]

    db = sessionmaker(bind=db_engine)()
    job = JobRepository(db).claim_next()
    ConsultationExecutionEngine(db).execute(UUID(run_id), job=job)
    db.commit()
    db.close()

    arts = client.get(f"/v1/runs/{run_id}/artifacts", headers=headers)
    assert arts.status_code == 200
    assert len(arts.json()["artifacts"]) > 0

    pkg = client.get(f"/v1/runs/{run_id}/package", headers=headers)
    assert pkg.status_code == 200
    assert "manifest" in pkg.json()
