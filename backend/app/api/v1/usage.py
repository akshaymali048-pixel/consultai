"""
CONSULTAI Usage API Routes
==========================
Purpose: HTTP endpoints for LLM cost and token reporting.
Why it exists: Phase 1.5 cost visibility per COST_TRACKING_DESIGN.
Dependencies: UsageService, workspace/run access checks.
Future extension: Export CSV; budget alerts.
"""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id
from app.application.exceptions import ForbiddenError, NotFoundError
from app.application.usage.service import UsageService
from app.infrastructure.persistence.database import get_db
from app.infrastructure.persistence.repositories import ProjectRepository, RunRepository, WorkspaceRepository

router = APIRouter(tags=["usage"])


def _ensure_run_access(db: Session, run_id: UUID, user_id: UUID) -> None:
    runs = RunRepository(db)
    projects = ProjectRepository(db)
    workspaces = WorkspaceRepository(db)
    run = runs.get_by_id(run_id)
    if not run:
        raise NotFoundError("Run")
    project = projects.get_by_id(run.project_id)
    if not project or not workspaces.user_has_access(project.workspace_id, user_id):
        raise ForbiddenError("No access to this run")


def _ensure_workspace_access(db: Session, workspace_id: UUID, user_id: UUID) -> None:
    if not WorkspaceRepository(db).user_has_access(workspace_id, user_id):
        raise ForbiddenError("No access to this workspace")


@router.get("/runs/{run_id}/usage")
def get_run_usage(
    run_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    _ensure_run_access(db, run_id, user_id)
    return UsageService(db).get_run_usage(run_id)


@router.get("/workspaces/{workspace_id}/usage")
def get_workspace_usage(
    workspace_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
    from_date: datetime | None = Query(None, alias="from"),
    to_date: datetime | None = Query(None, alias="to"),
):
    _ensure_workspace_access(db, workspace_id, user_id)
    return UsageService(db).get_workspace_usage(workspace_id, from_date, to_date)


@router.get("/workspaces/{workspace_id}/usage/by-model")
def get_workspace_usage_by_model(
    workspace_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
    from_date: datetime | None = Query(None, alias="from"),
    to_date: datetime | None = Query(None, alias="to"),
):
    _ensure_workspace_access(db, workspace_id, user_id)
    return UsageService(db).get_workspace_usage_by_model(workspace_id, from_date, to_date)


@router.get("/workspaces/{workspace_id}/usage/by-agent")
def get_workspace_usage_by_agent(
    workspace_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
    from_date: datetime | None = Query(None, alias="from"),
    to_date: datetime | None = Query(None, alias="to"),
):
    _ensure_workspace_access(db, workspace_id, user_id)
    return UsageService(db).get_workspace_usage_by_agent(workspace_id, from_date, to_date)


@router.get("/workspaces/{workspace_id}/usage/daily")
def get_workspace_usage_daily(
    workspace_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
    days: int = Query(30, ge=1, le=365),
):
    _ensure_workspace_access(db, workspace_id, user_id)
    return UsageService(db).get_workspace_daily(workspace_id, days)
