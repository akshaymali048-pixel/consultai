"""
CONSULTAI Project Routes
========================
Purpose: HTTP endpoints for project CRUD within workspaces.
Why it exists: Projects anchor product ideas and consultation runs.
Dependencies: ProjectService, project schemas.
Future extension: Archive; duplicate; search.
"""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id
from app.api.schemas.project import ProjectCreateRequest, ProjectResponse, ProjectUpdateRequest
from app.application.projects.service import ProjectService
from app.domain.enums import ProjectStatus
from app.infrastructure.persistence.database import get_db

router = APIRouter(tags=["projects"])


@router.get("/workspaces/{workspace_id}/projects", response_model=list[ProjectResponse])
def list_projects(
    workspace_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return ProjectService(db).list_projects(workspace_id, user_id)


@router.post("/workspaces/{workspace_id}/projects", response_model=ProjectResponse, status_code=201)
def create_project(
    workspace_id: UUID,
    body: ProjectCreateRequest,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return ProjectService(db).create_project(workspace_id, user_id, body.title, body.product_idea)


@router.get("/projects/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return ProjectService(db).get_project(project_id, user_id)


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: UUID,
    body: ProjectUpdateRequest,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    status = ProjectStatus(body.status) if body.status else None
    return ProjectService(db).update_project(
        project_id, user_id, title=body.title, product_idea=body.product_idea, status=status
    )
