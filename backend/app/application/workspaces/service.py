"""
CONSULTAI Workspace Use Cases
=============================
Purpose: Create and list workspaces; enforce membership access.
Why it exists: Multi-tenant boundary for all project resources.
Dependencies: WorkspaceRepository, AuditRepository.
Future extension: Invitations; SSO; custom roles.
"""

import re
import uuid
from uuid import UUID

from sqlalchemy.orm import Session

from app.application.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.domain.enums import UserRole
from app.infrastructure.persistence.repositories import AuditRepository, WorkspaceRepository


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:80] or f"workspace-{uuid.uuid4().hex[:8]}"


class WorkspaceService:
    """Workspace management use cases."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._workspaces = WorkspaceRepository(db)
        self._audit = AuditRepository(db)

    def _ensure_access(self, workspace_id: UUID, user_id: UUID) -> None:
        if not self._workspaces.user_has_access(workspace_id, user_id):
            raise ForbiddenError("No access to this workspace")

    def list_workspaces(self, user_id: UUID) -> list[dict]:
        workspaces = self._workspaces.list_for_user(user_id)
        return [
            {
                "id": str(w.id),
                "name": w.name,
                "slug": w.slug,
                "owner_id": str(w.owner_id),
                "created_at": w.created_at.isoformat(),
            }
            for w in workspaces
        ]

    def create_workspace(self, user_id: UUID, name: str) -> dict:
        slug = _slugify(name)
        base = slug
        counter = 1
        while self._workspaces.get_by_slug(slug):
            slug = f"{base}-{counter}"
            counter += 1
        workspace = self._workspaces.create(name, slug, user_id)
        self._audit.log(
            "workspace.created",
            "workspace",
            actor_id=user_id,
            workspace_id=workspace.id,
            resource_id=workspace.id,
        )
        self._db.commit()
        return {
            "id": str(workspace.id),
            "name": workspace.name,
            "slug": workspace.slug,
            "owner_id": str(workspace.owner_id),
        }

    def get_workspace(self, workspace_id: UUID, user_id: UUID) -> dict:
        self._ensure_access(workspace_id, user_id)
        workspace = self._workspaces.get_by_id(workspace_id)
        if not workspace:
            raise NotFoundError("Workspace")
        role = self._workspaces.get_member_role(workspace_id, user_id)
        return {
            "id": str(workspace.id),
            "name": workspace.name,
            "slug": workspace.slug,
            "owner_id": str(workspace.owner_id),
            "settings": workspace.settings,
            "role": role.value if role else None,
        }
