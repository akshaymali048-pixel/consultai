"""Shared delivery roadmap phase model for specialist agents."""

from pydantic import BaseModel, Field


class DeliveryPhase(BaseModel):
    name: str
    goals: list[str] = Field(default_factory=list)
    duration_weeks: int = 1
