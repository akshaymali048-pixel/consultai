"""
CONSULTAI Worker Entry Point (Phase 1.5)
========================================
Purpose: Claim jobs from PostgreSQL and execute consultation runs.
Why it exists: Durable at-least-once processing per ADR-0010.
Dependencies: JobRepository, ConsultationExecutionEngine.
Future extension: Graceful SIGTERM; concurrent workers.
"""

import os
import time

from app.agents.engine.execution_engine import ConsultationExecutionEngine
from app.infrastructure.llm.factory import get_llm_client
from app.config.logging import configure_logging, get_logger
from app.config.settings import get_settings
from app.infrastructure.jobs.job_repository import JobRepository
from app.infrastructure.persistence.database import SessionLocal
from app.infrastructure.persistence.models import ConsultationRunModel
from app.domain.enums import JobStatus, RunStatus

configure_logging()
logger = get_logger(__name__)


def process_claimed_job(db, job) -> None:
    """Execute a claimed job."""
    engine = ConsultationExecutionEngine(db, worker_id=job.locked_by)
    try:
        engine.execute(job.run_id, job=job)
    except Exception:
        logger.exception("job_failed", run_id=str(job.run_id))
        db.rollback()
        job = JobRepository(db, job.locked_by or "worker-1").get_by_run_id(job.run_id)
        run = db.get(ConsultationRunModel, job.run_id) if job else None
        if job:
            jobs = JobRepository(db)
            jobs.mark_failed(job, "Unhandled worker exception")
        if run and run.status == RunStatus.RUNNING:
            run.status = RunStatus.FAILED
            run.error_summary = "Unhandled worker exception"
        db.commit()


def main() -> None:
    settings = get_settings()
    worker_id = os.environ.get("WORKER_ID") or settings.worker_id or f"worker-{os.getpid()}"
    client = get_llm_client()
    logger.info(
        "worker_started",
        mode=settings.agent_execution_mode,
        worker_id=worker_id,
        pid=os.getpid(),
        llm_client=type(client).__name__,
        llm_provider=getattr(client, "provider", None),
        graph_version=settings.graph_version,
    )
    if settings.agent_execution_mode == "llm" and getattr(client, "provider", None) == "stub":
        logger.warning(
            "worker_stub_llm_client_active",
            hint="Runs will produce [STUB] artifacts. Check API keys and stop duplicate workers.",
        )
    while True:
        db = SessionLocal()
        try:
            jobs = JobRepository(db, worker_id)
            released = jobs.release_expired_locks()
            if released:
                db.commit()
                logger.info("released_stale_jobs", count=released)
            job = jobs.claim_next()
            if job:
                if job.status == JobStatus.CANCELLED:
                    db.commit()
                    continue
                logger.info("job_claimed", run_id=str(job.run_id), attempt=job.attempt_count)
                process_claimed_job(db, job)
            else:
                db.commit()
                time.sleep(settings.worker_poll_interval_seconds)
        except Exception:
            logger.exception("worker_loop_error")
            db.rollback()
        finally:
            db.close()


if __name__ == "__main__":
    main()
