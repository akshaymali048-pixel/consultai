"""
CONSULTAI Workspace Routes
==========================
Purpose: HTTP endpoints for workspace listing and creation.
Why it exists: Multi-tenant entry point for organizing projects.
Dependencies: WorkspaceService, workspace schemas.
Future extension: Member management; settings PATCH.
"""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id
from app.api.schemas.workspace import WorkspaceCreateRequest, WorkspaceResponse
from app.application.workspaces.service import WorkspaceService
from app.infrastructure.persistence.database import get_db

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=list[WorkspaceResponse])
def list_workspaces(user_id: UUID = Depends(get_current_user_id), db: Session = Depends(get_db)):
    return WorkspaceService(db).list_workspaces(user_id)


@router.post("", response_model=WorkspaceResponse, status_code=201)
def create_workspace(
    body: WorkspaceCreateRequest,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return WorkspaceService(db).create_workspace(user_id, body.name)


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
def get_workspace(
    workspace_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return WorkspaceService(db).get_workspace(workspace_id, user_id)
