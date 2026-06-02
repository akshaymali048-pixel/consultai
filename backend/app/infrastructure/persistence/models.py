"""
CONSULTAI SQLAlchemy ORM Models
===============================
Purpose: Map PostgreSQL tables to Python classes for persistence.
Why it exists: Alembic autogenerate and repositories require declarative models.
Dependencies: SQLAlchemy 2.0, app.domain.enums.
Future extension: Soft-delete columns; full-text search vectors; partitioning.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import INET, JSONB, UUID


def _json_type():
    """PostgreSQL JSONB in production; JSON for SQLite tests."""
    return JSON().with_variant(JSONB(), "postgresql")


def _inet_type():
    """PostgreSQL INET in production; String for SQLite tests."""
    return String(45).with_variant(INET(), "postgresql")
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from enum import StrEnum

from app.domain.enums import (
    AgentType,
    ArtifactType,
    ExecutionStatus,
    JobStatus,
    ProjectStatus,
    RunStatus,
    UserRole,
)


def _pg_str_enum(enum_cls: type[StrEnum], name: str, **kwargs):
    """PostgreSQL native enum using StrEnum values (not member names)."""
    return Enum(
        enum_cls,
        name=name,
        native_enum=True,
        values_callable=lambda e: [m.value for m in e],
        **kwargs,
    )


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    refresh_tokens: Mapped[list["RefreshTokenModel"]] = relationship(back_populates="user")
    owned_workspaces: Mapped[list["WorkspaceModel"]] = relationship(back_populates="owner")


class WorkspaceModel(Base):
    __tablename__ = "workspaces"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    settings: Mapped[dict] = mapped_column(_json_type(), default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    owner: Mapped["UserModel"] = relationship(back_populates="owned_workspaces")
    members: Mapped[list["WorkspaceMemberModel"]] = relationship(back_populates="workspace")
    projects: Mapped[list["ProjectModel"]] = relationship(back_populates="workspace")


class WorkspaceMemberModel(Base):
    __tablename__ = "workspace_members"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_workspace_user"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role: Mapped[UserRole] = mapped_column(_pg_str_enum(UserRole, "user_role"), nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    workspace: Mapped["WorkspaceModel"] = relationship(back_populates="members")
    user: Mapped["UserModel"] = relationship()


class ProjectModel(Base):
    __tablename__ = "projects"
    __table_args__ = (Index("idx_projects_workspace", "workspace_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    product_idea: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[ProjectStatus] = mapped_column(
        _pg_str_enum(ProjectStatus, "project_status"),
        default=ProjectStatus.DRAFT,
        nullable=False,
    )
    metadata_: Mapped[dict] = mapped_column("metadata", _json_type(), default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    workspace: Mapped["WorkspaceModel"] = relationship(back_populates="projects")
    runs: Mapped[list["ConsultationRunModel"]] = relationship(back_populates="project")


class ConsultationRunModel(Base):
    __tablename__ = "consultation_runs"
    __table_args__ = (
        UniqueConstraint("project_id", "version", name="uq_project_run_version"),
        Index("idx_runs_project_status", "project_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[RunStatus] = mapped_column(
        _pg_str_enum(RunStatus, "run_status"),
        default=RunStatus.PENDING,
        nullable=False,
    )
    graph_version: Mapped[str] = mapped_column(String(50), default="v1-phase1", nullable=False)
    phase: Mapped[int] = mapped_column(SmallInteger, default=1, nullable=False)
    config: Mapped[dict] = mapped_column(_json_type(), default=dict, nullable=False)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cancel_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped["ProjectModel"] = relationship(back_populates="runs")
    executions: Mapped[list["AgentExecutionModel"]] = relationship(back_populates="run")
    jobs: Mapped[list["RunJobModel"]] = relationship(back_populates="run")


class AgentExecutionModel(Base):
    __tablename__ = "agent_executions"
    __table_args__ = (
        UniqueConstraint("run_id", "agent_type", name="uq_run_agent"),
        Index("idx_executions_run", "run_id", "sequence_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consultation_runs.id", ondelete="CASCADE"), nullable=False
    )
    agent_type: Mapped[AgentType] = mapped_column(_pg_str_enum(AgentType, "agent_type"), nullable=False)
    sequence_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    status: Mapped[ExecutionStatus] = mapped_column(
        _pg_str_enum(ExecutionStatus, "execution_status"),
        default=ExecutionStatus.PENDING,
        nullable=False,
    )
    input_context: Mapped[dict] = mapped_column(_json_type(), default=dict, nullable=False)
    output_payload: Mapped[dict | None] = mapped_column(_json_type(), nullable=True)
    token_usage: Mapped[dict | None] = mapped_column(_json_type(), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(SmallInteger, default=3, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    langgraph_node: Mapped[str | None] = mapped_column(String(100), nullable=True)
    checkpoint_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    run: Mapped["ConsultationRunModel"] = relationship(back_populates="executions")
    artifacts: Mapped[list["AgentArtifactModel"]] = relationship(back_populates="execution")


class AgentArtifactModel(Base):
    __tablename__ = "agent_artifacts"
    __table_args__ = (Index("idx_artifacts_execution", "execution_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    execution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False
    )
    artifact_type: Mapped[ArtifactType] = mapped_column(
        _pg_str_enum(ArtifactType, "artifact_type"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    structured_data: Mapped[dict | None] = mapped_column(_json_type(), nullable=True)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    execution: Mapped["AgentExecutionModel"] = relationship(back_populates="artifacts")


class RefreshTokenModel(Base):
    __tablename__ = "refresh_tokens"
    __table_args__ = (Index("idx_refresh_tokens_user", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    family_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user_agent: Mapped[str | None] = mapped_column(String(500), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(_inet_type(), nullable=True)

    user: Mapped["UserModel"] = relationship(back_populates="refresh_tokens")


class RunJobModel(Base):
    __tablename__ = "run_jobs"
    __table_args__ = (
        Index("idx_run_jobs_claim", "status", "created_at"),
        UniqueConstraint("run_id", name="uq_run_jobs_run_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consultation_runs.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[JobStatus] = mapped_column(
        _pg_str_enum(JobStatus, "job_status"),
        default=JobStatus.PENDING,
        nullable=False,
    )
    attempt_count: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(SmallInteger, default=5, nullable=False)
    locked_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    visibility_timeout_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    run: Mapped["ConsultationRunModel"] = relationship(back_populates="jobs")


class RunEventModel(Base):
    __tablename__ = "run_events"
    __table_args__ = (Index("idx_run_events_run_id", "run_id", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consultation_runs.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    payload: Mapped[dict] = mapped_column(_json_type(), default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LLMUsageModel(Base):
    __tablename__ = "llm_usage"
    __table_args__ = (
        Index("idx_llm_usage_workspace_time", "workspace_id", "created_at"),
        Index("idx_llm_usage_run", "run_id"),
        UniqueConstraint("execution_id", "attempt_number", name="uq_llm_usage_execution_attempt"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("consultation_runs.id", ondelete="CASCADE"))
    execution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_executions.id", ondelete="CASCADE")
    )
    agent_type: Mapped[AgentType] = mapped_column(
        _pg_str_enum(AgentType, "agent_type", create_constraint=False)
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Numeric(12, 6), default=0, nullable=False)
    execution_time_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attempt_number: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)
    metadata_: Mapped[dict] = mapped_column("metadata", _json_type(), default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditEventModel(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("idx_audit_workspace_time", "workspace_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id"), nullable=True
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    metadata_: Mapped[dict] = mapped_column("metadata", _json_type(), default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
