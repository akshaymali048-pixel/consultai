"""
CONSULTAI Domain Entities
=========================
Purpose: Lightweight dataclass representations of core business objects.
Why it exists: Use cases operate on domain types, not ORM models, per clean architecture.
Dependencies: dataclasses, uuid, datetime.
Future extension: Rich behavior methods (e.g. Run.can_retry()).
"""

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from app.domain.enums import (
    AgentType,
    ExecutionStatus,
    ProjectStatus,
    RunStatus,
    UserRole,
)


@dataclass(frozen=True)
class UserEntity:
    id: UUID
    email: str
    full_name: str
    is_active: bool
    created_at: datetime


@dataclass(frozen=True)
class WorkspaceEntity:
    id: UUID
    name: str
    slug: str
    owner_id: UUID
    created_at: datetime


@dataclass(frozen=True)
class WorkspaceMemberEntity:
    workspace_id: UUID
    user_id: UUID
    role: UserRole


@dataclass
class ProjectEntity:
    id: UUID
    workspace_id: UUID
    created_by: UUID
    title: str
    product_idea: str
    status: ProjectStatus
    created_at: datetime


@dataclass
class ConsultationRunEntity:
    id: UUID
    project_id: UUID
    version: int
    status: RunStatus
    graph_version: str
    phase: int
    created_by: UUID
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_summary: str | None = None


@dataclass
class AgentExecutionEntity:
    id: UUID
    run_id: UUID
    agent_type: AgentType
    sequence_order: int
    status: ExecutionStatus
    retry_count: int = 0
    max_retries: int = 3
    output_payload: dict | None = None
    error_message: str | None = None


@dataclass
class AgentArtifactEntity:
    id: UUID
    execution_id: UUID
    artifact_type: str
    title: str
    content_markdown: str | None = None
    structured_data: dict = field(default_factory=dict)
