"""
CONSULTAI Repository Layer
==========================
Purpose: Encapsulate SQLAlchemy queries for each aggregate.
Why it exists: Use cases depend on repositories, not raw ORM sessions.
Dependencies: SQLAlchemy Session, ORM models.
Future extension: Unit of Work pattern; read-optimized query repositories.
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.enums import (
    GRAPH_VERSION_DISCOVERY,
    GRAPH_VERSION_IMPLEMENTATION,
    GRAPH_VERSION_PHASE2,
    PHASE1_AGENT_SEQUENCE,
    PHASE2_AGENT_SEQUENCE,
    PHASE2_DISCOVERY_AGENT_SEQUENCE,
    PHASE2_IMPLEMENTATION_AGENT_SEQUENCE,
    AgentType,
    ExecutionStatus,
    ProjectStatus,
    RunStatus,
    UserRole,
)
from app.infrastructure.persistence.models import (
    AgentArtifactModel,
    AgentExecutionModel,
    AuditEventModel,
    ConsultationRunModel,
    ProjectModel,
    RefreshTokenModel,
    UserModel,
    WorkspaceMemberModel,
    WorkspaceModel,
)


class UserRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_email(self, email: str) -> UserModel | None:
        return self._db.scalar(select(UserModel).where(UserModel.email == email.lower()))

    def get_by_id(self, user_id: UUID) -> UserModel | None:
        return self._db.get(UserModel, user_id)

    def create(self, email: str, password_hash: str, full_name: str) -> UserModel:
        user = UserModel(email=email.lower(), password_hash=password_hash, full_name=full_name)
        self._db.add(user)
        self._db.flush()
        return user


class WorkspaceRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, workspace_id: UUID) -> WorkspaceModel | None:
        return self._db.get(WorkspaceModel, workspace_id)

    def get_by_slug(self, slug: str) -> WorkspaceModel | None:
        return self._db.scalar(select(WorkspaceModel).where(WorkspaceModel.slug == slug))

    def list_for_user(self, user_id: UUID) -> list[WorkspaceModel]:
        stmt = (
            select(WorkspaceModel)
            .join(WorkspaceMemberModel)
            .where(WorkspaceMemberModel.user_id == user_id)
            .order_by(WorkspaceModel.created_at.desc())
        )
        return list(self._db.scalars(stmt).all())

    def create(self, name: str, slug: str, owner_id: UUID) -> WorkspaceModel:
        workspace = WorkspaceModel(name=name, slug=slug, owner_id=owner_id)
        self._db.add(workspace)
        self._db.flush()
        member = WorkspaceMemberModel(
            workspace_id=workspace.id,
            user_id=owner_id,
            role=UserRole.OWNER,
        )
        self._db.add(member)
        return workspace

    def user_has_access(self, workspace_id: UUID, user_id: UUID) -> bool:
        stmt = select(WorkspaceMemberModel.id).where(
            WorkspaceMemberModel.workspace_id == workspace_id,
            WorkspaceMemberModel.user_id == user_id,
        )
        return self._db.scalar(stmt) is not None

    def get_member_role(self, workspace_id: UUID, user_id: UUID) -> UserRole | None:
        stmt = select(WorkspaceMemberModel.role).where(
            WorkspaceMemberModel.workspace_id == workspace_id,
            WorkspaceMemberModel.user_id == user_id,
        )
        return self._db.scalar(stmt)


class ProjectRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, project_id: UUID) -> ProjectModel | None:
        return self._db.get(ProjectModel, project_id)

    def list_by_workspace(self, workspace_id: UUID, limit: int = 50, offset: int = 0) -> list[ProjectModel]:
        stmt = (
            select(ProjectModel)
            .where(ProjectModel.workspace_id == workspace_id)
            .order_by(ProjectModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._db.scalars(stmt).all())

    def create(
        self,
        workspace_id: UUID,
        created_by: UUID,
        title: str,
        product_idea: str,
    ) -> ProjectModel:
        project = ProjectModel(
            workspace_id=workspace_id,
            created_by=created_by,
            title=title,
            product_idea=product_idea,
            status=ProjectStatus.DRAFT,
        )
        self._db.add(project)
        self._db.flush()
        return project

    def update(self, project: ProjectModel, **kwargs) -> ProjectModel:
        for key, value in kwargs.items():
            if hasattr(project, key) and value is not None:
                setattr(project, key, value)
        self._db.flush()
        return project


class RunRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, run_id: UUID) -> ConsultationRunModel | None:
        return self._db.get(ConsultationRunModel, run_id)

    def list_by_project(self, project_id: UUID) -> list[ConsultationRunModel]:
        stmt = (
            select(ConsultationRunModel)
            .where(ConsultationRunModel.project_id == project_id)
            .order_by(ConsultationRunModel.version.desc())
        )
        return list(self._db.scalars(stmt).all())

    def next_version(self, project_id: UUID) -> int:
        current = self._db.scalar(
            select(func.coalesce(func.max(ConsultationRunModel.version), 0)).where(
                ConsultationRunModel.project_id == project_id
            )
        )
        return int(current or 0) + 1

    def create_run(
        self,
        project_id: UUID,
        created_by: UUID,
        graph_version: str,
        phase: int,
        config: dict,
    ) -> ConsultationRunModel:
        version = self.next_version(project_id)
        run = ConsultationRunModel(
            project_id=project_id,
            version=version,
            status=RunStatus.PENDING,
            graph_version=graph_version,
            phase=phase,
            config=config,
            created_by=created_by,
        )
        self._db.add(run)
        self._db.flush()
        self._seed_executions(run.id, graph_version)
        return run

    def _seed_executions(self, run_id: UUID, graph_version: str) -> None:
        if graph_version == GRAPH_VERSION_PHASE2:
            sequence = PHASE2_AGENT_SEQUENCE
        elif graph_version == GRAPH_VERSION_DISCOVERY:
            sequence = PHASE2_DISCOVERY_AGENT_SEQUENCE
        elif graph_version == GRAPH_VERSION_IMPLEMENTATION:
            sequence = PHASE2_IMPLEMENTATION_AGENT_SEQUENCE
        else:
            sequence = PHASE1_AGENT_SEQUENCE
        for order, agent in enumerate(sequence, start=1):
            execution = AgentExecutionModel(
                run_id=run_id,
                agent_type=agent,
                sequence_order=order,
                status=ExecutionStatus.PENDING,
                langgraph_node=agent.value,
            )
            self._db.add(execution)
        self._db.flush()

    def update_status(self, run: ConsultationRunModel, status: RunStatus, error: str | None = None) -> None:
        run.status = status
        if status == RunStatus.RUNNING and run.started_at is None:
            run.started_at = datetime.now(UTC)
        if status in (RunStatus.COMPLETED, RunStatus.FAILED, RunStatus.PARTIAL, RunStatus.CANCELLED):
            run.completed_at = datetime.now(UTC)
        if error:
            run.error_summary = error
        self._db.flush()

    def get_executions(self, run_id: UUID) -> list[AgentExecutionModel]:
        stmt = (
            select(AgentExecutionModel)
            .where(AgentExecutionModel.run_id == run_id)
            .order_by(AgentExecutionModel.sequence_order)
        )
        return list(self._db.scalars(stmt).all())

    def get_execution_by_agent(self, run_id: UUID, agent_type: AgentType) -> AgentExecutionModel | None:
        stmt = select(AgentExecutionModel).where(
            AgentExecutionModel.run_id == run_id,
            AgentExecutionModel.agent_type == agent_type,
        )
        return self._db.scalar(stmt)


class RefreshTokenRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    @staticmethod
    def _hash_token(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def create(self, user_id: UUID, user_agent: str | None = None) -> tuple[str, RefreshTokenModel]:
        raw_token = secrets.token_urlsafe(48)
        family_id = uuid.uuid4()
        settings_days = 7
        from app.config.settings import get_settings

        settings_days = get_settings().jwt_refresh_token_expire_days
        model = RefreshTokenModel(
            user_id=user_id,
            token_hash=self._hash_token(raw_token),
            family_id=family_id,
            expires_at=datetime.now(UTC) + timedelta(days=settings_days),
            user_agent=user_agent,
        )
        self._db.add(model)
        self._db.flush()
        return raw_token, model

    def get_valid(self, raw_token: str) -> RefreshTokenModel | None:
        token_hash = self._hash_token(raw_token)
        stmt = select(RefreshTokenModel).where(
            RefreshTokenModel.token_hash == token_hash,
            RefreshTokenModel.revoked_at.is_(None),
            RefreshTokenModel.expires_at > datetime.now(UTC),
        )
        return self._db.scalar(stmt)

    def revoke(self, token: RefreshTokenModel) -> None:
        token.revoked_at = datetime.now(UTC)
        self._db.flush()

    def revoke_family(self, family_id: UUID) -> None:
        stmt = select(RefreshTokenModel).where(RefreshTokenModel.family_id == family_id)
        for token in self._db.scalars(stmt).all():
            token.revoked_at = datetime.now(UTC)
        self._db.flush()


class AuditRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def log(
        self,
        action: str,
        resource_type: str,
        actor_id: UUID | None = None,
        workspace_id: UUID | None = None,
        resource_id: UUID | None = None,
        metadata: dict | None = None,
    ) -> None:
        event = AuditEventModel(
            action=action,
            resource_type=resource_type,
            actor_id=actor_id,
            workspace_id=workspace_id,
            resource_id=resource_id,
            metadata_=metadata or {},
        )
        self._db.add(event)
