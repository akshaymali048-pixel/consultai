"""
CONSULTAI Consultation Run Use Cases (Phase 1.5)
================================================
Purpose: Start, query, cancel, retry runs with durable PostgreSQL jobs.
Why it exists: Atomic run+job creation; no Redis queue dependency.
Dependencies: RunRepository, JobRepository, RunEventPublisher.
Future extension: Scheduled runs; run templates.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.application.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.config.settings import get_settings
from app.domain.enums import RunStatus
from app.infrastructure.jobs.job_repository import JobRepository
from app.infrastructure.persistence.repositories import (
    AuditRepository,
    ProjectRepository,
    RunRepository,
    WorkspaceRepository,
)
from app.infrastructure.redis.events import RunEventPublisher


class RunService:
    """Consultation run management use cases."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._runs = RunRepository(db)
        self._projects = ProjectRepository(db)
        self._workspaces = WorkspaceRepository(db)
        self._audit = AuditRepository(db)
        self._jobs = JobRepository(db)
        self._events = RunEventPublisher(db)

    def _ensure_project_access(self, project_id: UUID, user_id: UUID):
        project = self._projects.get_by_id(project_id)
        if not project:
            raise NotFoundError("Project")
        if not self._workspaces.user_has_access(project.workspace_id, user_id):
            raise ForbiddenError("No access to this project")
        return project

    def start_run(self, project_id: UUID, user_id: UUID, config: dict | None = None) -> dict:
        project = self._ensure_project_access(project_id, user_id)
        active = [
            r
            for r in self._runs.list_by_project(project_id)
            if r.status in (RunStatus.PENDING, RunStatus.QUEUED, RunStatus.RUNNING)
        ]
        if active:
            raise ConflictError("A run is already in progress for this project")

        settings = get_settings()
        run = self._runs.create_run(
            project_id=project_id,
            created_by=user_id,
            graph_version=settings.graph_version,
            phase=settings.graph_phase,
            config=config or {},
        )
        run.status = RunStatus.QUEUED
        self._jobs.create_for_run(run.id)
        self._audit.log(
            "run.started",
            "consultation_run",
            actor_id=user_id,
            workspace_id=project.workspace_id,
            resource_id=run.id,
        )
        self._events.publish(
            run.id,
            "run_queued",
            {"run_id": str(run.id), "project_id": str(project_id)},
        )
        self._db.commit()
        return self._run_to_dict(run)

    def get_run(self, run_id: UUID, user_id: UUID) -> dict:
        run = self._runs.get_by_id(run_id)
        if not run:
            raise NotFoundError("Run")
        self._ensure_project_access(run.project_id, user_id)
        executions = self._runs.get_executions(run_id)
        data = self._run_to_dict(run)
        data["executions"] = [self._execution_to_dict(e) for e in executions]
        return data

    def list_runs(self, project_id: UUID, user_id: UUID) -> list[dict]:
        self._ensure_project_access(project_id, user_id)
        return [self._run_to_dict(r) for r in self._runs.list_by_project(project_id)]

    def cancel_run(self, run_id: UUID, user_id: UUID) -> dict:
        run = self._runs.get_by_id(run_id)
        if not run:
            raise NotFoundError("Run")
        self._ensure_project_access(run.project_id, user_id)
        if run.status not in (RunStatus.PENDING, RunStatus.QUEUED, RunStatus.RUNNING):
            raise ConflictError("Run cannot be cancelled in current status")
        run.cancel_requested_at = datetime.now(UTC)
        self._jobs.cancel_pending(run_id)
        self._runs.update_status(run, RunStatus.CANCELLED)
        self._events.publish(run_id, "run_cancelled", {"run_id": str(run_id)})
        self._db.commit()
        return self._run_to_dict(run)

    def retry_run(self, run_id: UUID, user_id: UUID) -> dict:
        run = self._runs.get_by_id(run_id)
        if not run:
            raise NotFoundError("Run")
        self._ensure_project_access(run.project_id, user_id)
        if run.status not in (RunStatus.FAILED, RunStatus.PARTIAL, RunStatus.CANCELLED):
            raise ConflictError("Run cannot be retried in current status")
        run.status = RunStatus.QUEUED
        run.cancel_requested_at = None
        run.error_summary = None
        run.completed_at = None
        self._jobs.reset_for_retry(run_id)
        self._events.publish(run_id, "run_queued", {"run_id": str(run_id), "retry": True})
        self._db.commit()
        return self._run_to_dict(run)

    @staticmethod
    def _run_to_dict(run) -> dict:
        return {
            "id": str(run.id),
            "project_id": str(run.project_id),
            "version": run.version,
            "status": run.status.value,
            "graph_version": run.graph_version,
            "phase": run.phase,
            "config": run.config,
            "error_summary": run.error_summary,
            "cancel_requested_at": run.cancel_requested_at.isoformat() if run.cancel_requested_at else None,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "created_at": run.created_at.isoformat(),
        }

    @staticmethod
    def _execution_to_dict(execution) -> dict:
        return {
            "id": str(execution.id),
            "agent_type": execution.agent_type.value,
            "sequence_order": execution.sequence_order,
            "status": execution.status.value,
            "retry_count": execution.retry_count,
            "error_message": execution.error_message,
            "started_at": execution.started_at.isoformat() if execution.started_at else None,
            "completed_at": execution.completed_at.isoformat() if execution.completed_at else None,
        }
