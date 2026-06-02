"""
CONSULTAI System Architect Output Schema
=======================================
Purpose: Contract for architecture, tech stack, and data model outputs.
Why it exists: Backend/Frontend agents in Phase 2 depend on architect artifacts.
Dependencies: pydantic.
Future extension: Diagram URLs; ADR references; cost estimates.
"""

from pydantic import BaseModel, Field


class ServiceDefinition(BaseModel):
    name: str
    responsibility: str
    interfaces: list[str] = Field(default_factory=list)


class SystemArchitectOutput(BaseModel):
    architecture_overview: str
    tech_stack: dict[str, str]
    scalability_plan: str
    security_considerations: list[str] = Field(default_factory=list)
    database_schema_description: str
    services: list[ServiceDefinition]
    infrastructure_recommendations: list[str] = Field(default_factory=list)
