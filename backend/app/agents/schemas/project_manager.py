"""Project Manager agent output schema."""

from pydantic import BaseModel, Field


class SprintItem(BaseModel):
    name: str
    goals: list[str] = Field(default_factory=list)
    duration_weeks: int = 2


class ProjectManagerOutput(BaseModel):
    sprint_plan_summary: str
    sprints: list[SprintItem] = Field(default_factory=list)
    delivery_phases: list[str] = Field(default_factory=list)
    resource_roles: dict[str, str] = Field(default_factory=dict)
    total_estimated_weeks: int = 12
