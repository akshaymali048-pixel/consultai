"""
CONSULTAI Business Analyst Output Schema
========================================
Purpose: Contract for BA agent structured deliverables (BRD, user stories).
Why it exists: Downstream agents consume typed fields, not free-form text.
Dependencies: pydantic.
Future extension: Link user stories to acceptance criteria IDs.
"""

from pydantic import BaseModel, Field


class UserStory(BaseModel):
    id: str
    title: str
    description: str
    acceptance_criteria: list[str] = Field(default_factory=list)
    priority: str = "medium"


class BusinessAnalystOutput(BaseModel):
    brd_summary: str
    functional_requirements: list[str]
    non_functional_requirements: list[str]
    stakeholder_requirements: list[str]
    user_stories: list[UserStory]
    acceptance_criteria_global: list[str] = Field(default_factory=list)
