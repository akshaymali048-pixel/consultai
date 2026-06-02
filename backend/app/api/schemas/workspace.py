"""
CONSULTAI Workspace API Schemas
===============================
Purpose: HTTP contracts for workspace resources.
Why it exists: Validates API payloads separate from domain entities.
Dependencies: pydantic.
Future extension: Member invite schemas; billing plan fields.
"""

from pydantic import BaseModel, Field


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class WorkspaceResponse(BaseModel):
    id: str
    name: str
    slug: str
    owner_id: str
    created_at: str | None = None
    settings: dict | None = None
    role: str | None = None
