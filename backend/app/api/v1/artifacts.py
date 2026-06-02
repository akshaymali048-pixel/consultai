"""
CONSULTAI Artifacts API Routes
==============================
Purpose: List and retrieve consultation artifacts and final package.
Why it exists: Phase 2 output package delivery per PHASE2_DESIGN.md.
Dependencies: RunRepository, workspace access checks.
Future extension: Signed download URLs; ZIP export.
"""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id
from app.application.exceptions import ForbiddenError, NotFoundError
from app.domain.enums import ArtifactType
from app.infrastructure.persistence.database import get_db
from app.infrastructure.persistence.models import AgentArtifactModel, AgentExecutionModel
from app.infrastructure.persistence.repositories import ProjectRepository, RunRepository, WorkspaceRepository

router = APIRouter(tags=["artifacts"])


def _ensure_run_access(db: Session, run_id: UUID, user_id: UUID):
    runs = RunRepository(db)
    projects = ProjectRepository(db)
    workspaces = WorkspaceRepository(db)
    run = runs.get_by_id(run_id)
    if not run:
        raise NotFoundError("Run")
    project = projects.get_by_id(run.project_id)
    if not project or not workspaces.user_has_access(project.workspace_id, user_id):
        raise ForbiddenError("No access to this run")
    return run


@router.get("/runs/{run_id}/artifacts")
def list_run_artifacts(
    run_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    _ensure_run_access(db, run_id, user_id)
    rows = db.execute(
        select(AgentArtifactModel, AgentExecutionModel.agent_type)
        .join(AgentExecutionModel, AgentArtifactModel.execution_id == AgentExecutionModel.id)
        .where(AgentExecutionModel.run_id == run_id)
        .order_by(AgentArtifactModel.created_at)
    ).all()
    return {
        "run_id": str(run_id),
        "artifacts": [
            {
                "id": str(art.id),
                "artifact_type": art.artifact_type.value,
                "title": art.title,
                "version": art.version,
                "agent_type": agent_type.value,
                "created_at": art.created_at.isoformat() if art.created_at else None,
            }
            for art, agent_type in rows
        ],
    }


@router.get("/runs/{run_id}/artifacts/{artifact_type}")
def get_run_artifact_by_type(
    run_id: UUID,
    artifact_type: str,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    _ensure_run_access(db, run_id, user_id)
    try:
        atype = ArtifactType(artifact_type)
    except ValueError as exc:
        raise NotFoundError("Artifact type") from exc

    row = db.execute(
        select(AgentArtifactModel, AgentExecutionModel.agent_type)
        .join(AgentExecutionModel, AgentArtifactModel.execution_id == AgentExecutionModel.id)
        .where(
            AgentExecutionModel.run_id == run_id,
            AgentArtifactModel.artifact_type == atype,
        )
        .order_by(AgentArtifactModel.version.desc())
        .limit(1)
    ).first()
    if not row:
        raise NotFoundError("Artifact")
    art, agent_type = row
    return {
        "id": str(art.id),
        "run_id": str(run_id),
        "artifact_type": art.artifact_type.value,
        "title": art.title,
        "version": art.version,
        "agent_type": agent_type.value,
        "content_markdown": art.content_markdown,
        "structured_data": art.structured_data,
    }


@router.get("/runs/{run_id}/package")
def get_consultation_package(
    run_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    run = _ensure_run_access(db, run_id, user_id)
    row = db.execute(
        select(AgentArtifactModel)
        .join(AgentExecutionModel, AgentArtifactModel.execution_id == AgentExecutionModel.id)
        .where(
            AgentExecutionModel.run_id == run_id,
            AgentArtifactModel.artifact_type == ArtifactType.CONSULTATION_PACKAGE,
        )
        .order_by(AgentArtifactModel.version.desc())
        .limit(1)
    ).first()
    if not row:
        raise NotFoundError("Consultation package")
    art_row = row[0]
    if not art_row:
        raise NotFoundError("Consultation package")
    manifest = (art_row.structured_data or {}).get("manifest", [])
    return {
        "run_id": str(run_id),
        "status": run.status.value,
        "package_ready": len((art_row.structured_data or {}).get("sections", [])) > 0,
        "version": art_row.version,
        "manifest": manifest,
        "structured_data": art_row.structured_data,
        "content_markdown": art_row.content_markdown,
    }
