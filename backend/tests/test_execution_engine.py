"""
CONSULTAI Execution Engine Tests
================================
Purpose: Verify end-to-end stub graph execution persists artifacts.
Why it exists: Core product loop must work without Redis/LLM in unit tests.
Dependencies: SQLAlchemy in-memory DB, ConsultationExecutionEngine.
Future extension: Mock Redis publisher; partial failure retry cases.
"""

from uuid import UUID

from app.agents.engine.execution_engine import ConsultationExecutionEngine
from app.application.auth.service import AuthService
from app.application.projects.service import ProjectService
from app.application.runs.service import RunService
from app.domain.enums import RunStatus


def test_execution_engine_completes_run(db_engine):
    from sqlalchemy.orm import sessionmaker

    Session = sessionmaker(bind=db_engine)
    db = Session()
    auth = AuthService(db).register("exec@test.com", "password123", "Exec User")
    user_id = UUID(auth["user"]["id"])
    workspace_id = UUID(auth["workspace"]["id"])

    project = ProjectService(db).create_project(
        workspace_id,
        user_id,
        "Test",
        "A sufficiently long product idea for validation requirements here.",
    )
    run = RunService(db).start_run(UUID(project["id"]), user_id)
    run_id = UUID(run["id"])
    from app.infrastructure.jobs.job_repository import JobRepository

    job = JobRepository(db).claim_next()
    ConsultationExecutionEngine(db).execute(run_id, job=job)

    final = RunService(db).get_run(run_id, user_id)
    assert final["status"] in (RunStatus.COMPLETED.value, RunStatus.PARTIAL.value)
    assert len(final["executions"]) == 3
    completed = [e for e in final["executions"] if e["status"] == "completed"]
    assert len(completed) == 3
    db.close()
