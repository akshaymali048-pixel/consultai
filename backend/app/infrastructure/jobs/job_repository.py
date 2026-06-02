"""
CONSULTAI Job Repository
========================
Purpose: Claim, complete, fail, and dead-letter run jobs in PostgreSQL.
Why it exists: At-least-once durable processing with visibility timeout reclaim.
Dependencies: SQLAlchemy Session, RunJobModel, settings.
Future extension: Per-workspace fair scheduling weights.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.domain.enums import JobStatus, RunStatus
from app.infrastructure.persistence.models import ConsultationRunModel, RunJobModel


class JobRepository:
    """PostgreSQL job queue operations."""

    def __init__(self, db: Session, worker_id: str = "worker-1") -> None:
        self._db = db
        self._worker_id = worker_id
        self._settings = get_settings()

    def create_for_run(self, run_id: UUID) -> RunJobModel:
        """Create pending job in same transaction as run (caller commits)."""
        job = RunJobModel(
            run_id=run_id,
            status=JobStatus.PENDING,
            max_attempts=self._settings.job_max_attempts,
        )
        self._db.add(job)
        self._db.flush()
        return job

    def get_by_run_id(self, run_id: UUID) -> RunJobModel | None:
        return self._db.scalar(select(RunJobModel).where(RunJobModel.run_id == run_id))

    def cancel_pending(self, run_id: UUID) -> None:
        job = self.get_by_run_id(run_id)
        if job and job.status == JobStatus.PENDING:
            job.status = JobStatus.CANCELLED
            self._db.flush()

    def release_expired_locks(self) -> int:
        """Reset PROCESSING jobs past visibility timeout so workers can reclaim them."""
        now = datetime.now(UTC)
        jobs = list(
            self._db.scalars(
                select(RunJobModel).where(
                    RunJobModel.status == JobStatus.PROCESSING,
                    RunJobModel.visibility_timeout_at.is_not(None),
                    RunJobModel.visibility_timeout_at < now,
                )
            ).all()
        )
        for job in jobs:
            job.status = JobStatus.PENDING
            job.locked_by = None
            job.locked_at = None
            job.visibility_timeout_at = None
            run = self._db.get(ConsultationRunModel, job.run_id)
            if run and run.status == RunStatus.RUNNING:
                run.status = RunStatus.QUEUED
        if jobs:
            self._db.flush()
        return len(jobs)

    def claim_next(self) -> RunJobModel | None:
        """Claim one job using visibility timeout semantics."""
        now = datetime.now(UTC)
        timeout_seconds = self._settings.job_visibility_timeout_seconds
        visibility_deadline = now + timedelta(seconds=timeout_seconds)

        stmt = (
            select(RunJobModel)
            .where(
                or_(
                    RunJobModel.status == JobStatus.PENDING,
                    (
                        (RunJobModel.status == JobStatus.PROCESSING)
                        & (RunJobModel.visibility_timeout_at < now)
                    ),
                    (
                        (RunJobModel.status == JobStatus.FAILED)
                        & (RunJobModel.attempt_count < RunJobModel.max_attempts)
                    ),
                )
            )
            .order_by(RunJobModel.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        job = self._db.scalar(stmt)
        if not job:
            return None

        job.status = JobStatus.PROCESSING
        job.locked_by = self._worker_id
        job.locked_at = now
        job.visibility_timeout_at = visibility_deadline
        job.attempt_count += 1
        self._db.flush()
        return job

    def mark_completed(self, job: RunJobModel) -> None:
        job.status = JobStatus.COMPLETED
        job.locked_by = None
        job.visibility_timeout_at = None
        self._db.flush()

    def mark_failed(self, job: RunJobModel, error: str, *, retry: bool = True) -> None:
        job.last_error = error[:2000]
        job.locked_by = None
        if retry and job.attempt_count < job.max_attempts:
            job.status = JobStatus.FAILED
            job.visibility_timeout_at = None
        else:
            job.status = JobStatus.DEAD_LETTER
            job.visibility_timeout_at = None
        self._db.flush()

    def reset_for_retry(self, run_id: UUID) -> RunJobModel | None:
        """User-initiated retry: requeue job for failed/partial/cancelled runs."""
        job = self.get_by_run_id(run_id)
        if not job:
            return None
        if job.status == JobStatus.PENDING:
            return job
        job.status = JobStatus.PENDING
        job.attempt_count = 0
        job.last_error = None
        job.locked_by = None
        job.locked_at = None
        job.visibility_timeout_at = None
        self._db.flush()
        return job
