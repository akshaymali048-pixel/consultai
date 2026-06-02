"""
CONSULTAI Failure Recovery Tests (Phase 1.5)
============================================
Purpose: Validate durable jobs, DLQ, cancel, retry, usage per ADR-0017.
Why it exists: Regression safety for production hardening.
Dependencies: pytest, in-memory SQLite.
Future extension: Testcontainers integration job.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.agents.engine.execution_engine import ConsultationExecutionEngine
from app.application.auth.service import AuthService
from app.application.projects.service import ProjectService
from app.application.runs.service import RunService
from app.application.usage.service import UsageService
from app.domain.enums import JobStatus, RunStatus
from app.infrastructure.jobs.job_repository import JobRepository
from app.infrastructure.persistence.models import RunJobModel


def _setup_run(db):
    auth = AuthService(db).register("recovery@test.com", "password123", "Recovery")
    user_id = UUID(auth["user"]["id"])
    workspace_id = UUID(auth["workspace"]["id"])
    project = ProjectService(db).create_project(
        workspace_id,
        user_id,
        "Test",
        "A sufficiently long product idea for validation requirements here.",
    )
    run = RunService(db).start_run(UUID(project["id"]), user_id)
    return UUID(run["id"]), user_id, workspace_id


def test_atomic_run_and_job(db_engine):
    from sqlalchemy.orm import sessionmaker

    db = sessionmaker(bind=db_engine)()
    run_id, _, _ = _setup_run(db)
    from sqlalchemy import select

    job = db.scalar(select(RunJobModel).where(RunJobModel.run_id == run_id))
    assert job is not None
    assert job.status == JobStatus.PENDING
    db.close()


def test_job_reclaim_after_visibility_timeout(db_engine):
    from sqlalchemy.orm import sessionmaker

    db = sessionmaker(bind=db_engine)()
    run_id, _, _ = _setup_run(db)
    jobs = JobRepository(db, "w1")
    job = jobs.claim_next()
    assert job is not None
    job.visibility_timeout_at = datetime.now(UTC) - timedelta(seconds=1)
    job.status = JobStatus.PROCESSING
    db.commit()

    job2 = JobRepository(db, "w2").claim_next()
    assert job2 is not None
    assert job2.run_id == run_id
    db.close()


def test_execution_completes_with_usage(db_engine):
    from sqlalchemy.orm import sessionmaker

    db = sessionmaker(bind=db_engine)()
    run_id, user_id, _ = _setup_run(db)
    job = JobRepository(db).claim_next()
    ConsultationExecutionEngine(db).execute(run_id, job=job)
    db.commit()

    final = RunService(db).get_run(run_id, user_id)
    assert final["status"] in (RunStatus.COMPLETED.value, RunStatus.PARTIAL.value)
    usage = UsageService(db).get_run_usage(run_id)
    assert len(usage["agents"]) == 3
    db.close()


def test_cancel_before_worker_claim(db_engine):
    from sqlalchemy.orm import sessionmaker

    db = sessionmaker(bind=db_engine)()
    run_id, user_id, _ = _setup_run(db)
    RunService(db).cancel_run(run_id, user_id)
    job = JobRepository(db).claim_next()
    assert job is None or job.status == JobStatus.CANCELLED
    db.close()


def test_retry_run_requeues_job(db_engine):
    from sqlalchemy.orm import sessionmaker

    from app.infrastructure.persistence.models import ConsultationRunModel

    db = sessionmaker(bind=db_engine)()
    run_id, user_id, _ = _setup_run(db)
    job = JobRepository(db).claim_next()
    ConsultationExecutionEngine(db).execute(run_id, job=job)
    db.commit()
    run_model = db.get(ConsultationRunModel, run_id)
    run_model.status = RunStatus.FAILED
    db.commit()
    RunService(db).retry_run(run_id, user_id)
    job = JobRepository(db).get_by_run_id(run_id)
    assert job.status == JobStatus.PENDING
    db.close()
