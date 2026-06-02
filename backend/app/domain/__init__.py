"""
CONSULTAI Domain Layer
======================
Purpose: Business entities, enums, and invariants independent of frameworks.
Why it exists: Keeps core rules testable without HTTP or database imports.
Dependencies: Python stdlib, typing.
Future extension: Domain events; aggregate roots with invariant enforcement.
"""

from app.domain.enums import (
    AgentType,
    ArtifactType,
    ExecutionStatus,
    ProjectStatus,
    RunStatus,
    UserRole,
)

__all__ = [
    "AgentType",
    "ArtifactType",
    "ExecutionStatus",
    "ProjectStatus",
    "RunStatus",
    "UserRole",
]
