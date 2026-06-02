"""
CONSULTAI Project API Schemas
=============================
Purpose: HTTP contracts for project CRUD.
Why it exists: API boundary validation for product ideas and metadata.
Dependencies: pydantic.
Future extension: Bulk import; idea revision history.
"""

from pydantic import BaseModel, Field


class ProjectCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    product_idea: str = Field(min_length=20)


class ProjectUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=500)
    product_idea: str | None = Field(default=None, min_length=20)
    status: str | None = None


class ProjectResponse(BaseModel):
    id: str
    workspace_id: str
    created_by: str
    title: str
    product_idea: str
    status: str
    metadata: dict
    created_at: str
    updated_at: str
