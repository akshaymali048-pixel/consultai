"""
CONSULTAI Authentication Use Cases
==================================
Purpose: Register, login, refresh, logout workflows.
Why it exists: Centralizes auth business rules away from HTTP routes.
Dependencies: UserRepository, WorkspaceRepository, RefreshTokenRepository, JWT/password utils.
Future extension: Email verification; OAuth; MFA.
"""

import re
import uuid
from uuid import UUID

from sqlalchemy.orm import Session

from app.application.exceptions import ConflictError, UnauthorizedError, ValidationError
from app.config.settings import get_settings
from app.infrastructure.persistence.repositories import (
    AuditRepository,
    RefreshTokenRepository,
    UserRepository,
    WorkspaceRepository,
)
from app.infrastructure.security.jwt import create_access_token
from app.infrastructure.security.password import hash_password, verify_password


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:80] or f"workspace-{uuid.uuid4().hex[:8]}"


class AuthService:
    """Authentication and session management use cases."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._users = UserRepository(db)
        self._workspaces = WorkspaceRepository(db)
        self._refresh = RefreshTokenRepository(db)
        self._audit = AuditRepository(db)

    def register(self, email: str, password: str, full_name: str) -> dict:
        if len(password) < 8:
            raise ValidationError("Password must be at least 8 characters")
        if self._users.get_by_email(email):
            raise ConflictError("Email already registered")

        user = self._users.create(email, hash_password(password), full_name)
        workspace_name = f"{full_name.split()[0]}'s Workspace"
        slug = _slugify(workspace_name)
        base_slug = slug
        counter = 1
        while self._workspaces.get_by_slug(slug):
            slug = f"{base_slug}-{counter}"
            counter += 1
        workspace = self._workspaces.create(workspace_name, slug, user.id)

        raw_refresh, _ = self._refresh.create(user.id)
        access = create_access_token(user.id, user.email)
        self._audit.log("user.registered", "user", actor_id=user.id, workspace_id=workspace.id, resource_id=user.id)
        self._db.commit()

        return {
            "user": {"id": str(user.id), "email": user.email, "full_name": user.full_name},
            "workspace": {"id": str(workspace.id), "name": workspace.name, "slug": workspace.slug},
            "access_token": access,
            "refresh_token": raw_refresh,
            "token_type": "bearer",
        }

    def login(self, email: str, password: str, user_agent: str | None = None) -> dict:
        user = self._users.get_by_email(email)
        if not user or not verify_password(password, user.password_hash):
            raise UnauthorizedError("Invalid email or password")
        if not user.is_active:
            raise UnauthorizedError("Account is disabled")

        raw_refresh, _ = self._refresh.create(user.id, user_agent=user_agent)
        access = create_access_token(user.id, user.email)
        self._audit.log("user.login", "user", actor_id=user.id, resource_id=user.id)
        self._db.commit()

        return {
            "access_token": access,
            "refresh_token": raw_refresh,
            "token_type": "bearer",
        }

    def refresh(self, raw_refresh: str) -> dict:
        token = self._refresh.get_valid(raw_refresh)
        if not token:
            raise UnauthorizedError("Invalid or expired refresh token")

        user = self._users.get_by_id(token.user_id)
        if not user or not user.is_active:
            raise UnauthorizedError("User not found")

        self._refresh.revoke(token)
        new_raw, _ = self._refresh.create(user.id, user_agent=token.user_agent)
        access = create_access_token(user.id, user.email)
        self._db.commit()

        return {
            "access_token": access,
            "refresh_token": new_raw,
            "token_type": "bearer",
        }

    def logout(self, raw_refresh: str) -> None:
        token = self._refresh.get_valid(raw_refresh)
        if token:
            self._refresh.revoke_family(token.family_id)
            self._db.commit()

    def get_me(self, user_id: UUID) -> dict:
        user = self._users.get_by_id(user_id)
        if not user:
            raise UnauthorizedError("User not found")
        workspaces = self._workspaces.list_for_user(user_id)
        return {
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "workspaces": [
                {"id": str(w.id), "name": w.name, "slug": w.slug} for w in workspaces
            ],
        }
