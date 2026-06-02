"""
CONSULTAI Project Use Cases
===========================
Purpose: CRUD operations for product idea projects within workspaces.
Why it exists: Projects are the unit of consulting engagement.
Dependencies: ProjectRepository, WorkspaceRepository.
Future extension: Project templates; cloning; idea versioning.
"""

from uuid import UUID

from sqlalchemy.orm import Session

from app.application.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.domain.enums import ProjectStatus
from app.infrastructure.persistence.repositories import (
    AuditRepository,
    ProjectRepository,
    WorkspaceRepository,
)


class ProjectService:
    """Project management use cases."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._projects = ProjectRepository(db)
        self._workspaces = WorkspaceRepository(db)
        self._audit = AuditRepository(db)

    def _ensure_access(self, workspace_id: UUID, user_id: UUID) -> None:
        if not self._workspaces.user_has_access(workspace_id, user_id):
            raise ForbiddenError("No access to this workspace")

    def list_projects(self, workspace_id: UUID, user_id: UUID) -> list[dict]:
        self._ensure_access(workspace_id, user_id)
        projects = self._projects.list_by_workspace(workspace_id)
        return [self._to_dict(p) for p in projects]

    def create_project(
        self,
        workspace_id: UUID,
        user_id: UUID,
        title: str,
        product_idea: str,
    ) -> dict:
        self._ensure_access(workspace_id, user_id)
        if len(product_idea.strip()) < 20:
            raise ValidationError("Product idea must be at least 20 characters")
        project = self._projects.create(workspace_id, user_id, title, product_idea)
        self._audit.log(
            "project.created",
            "project",
            actor_id=user_id,
            workspace_id=workspace_id,
            resource_id=project.id,
        )
        self._db.commit()
        return self._to_dict(project)

    def get_project(self, project_id: UUID, user_id: UUID) -> dict:
        project = self._projects.get_by_id(project_id)
        if not project:
            raise NotFoundError("Project")
        self._ensure_access(project.workspace_id, user_id)
        return self._to_dict(project)

    def update_project(
        self,
        project_id: UUID,
        user_id: UUID,
        title: str | None = None,
        product_idea: str | None = None,
        status: ProjectStatus | None = None,
    ) -> dict:
        project = self._projects.get_by_id(project_id)
        if not project:
            raise NotFoundError("Project")
        self._ensure_access(project.workspace_id, user_id)
        updates = {}
        if title:
            updates["title"] = title
        if product_idea:
            updates["product_idea"] = product_idea
        if status:
            updates["status"] = status
        project = self._projects.update(project, **updates)
        self._db.commit()
        return self._to_dict(project)

    @staticmethod
    def _to_dict(project) -> dict:
        return {
            "id": str(project.id),
            "workspace_id": str(project.workspace_id),
            "created_by": str(project.created_by),
            "title": project.title,
            "product_idea": project.product_idea,
            "status": project.status.value,
            "metadata": project.metadata_,
            "created_at": project.created_at.isoformat(),
            "updated_at": project.updated_at.isoformat(),
        }
