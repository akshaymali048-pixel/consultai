"""
CONSULTAI Planner Agent Output Schema
=====================================
Purpose: Structured planning deliverables and shared context for downstream agents.
Why it exists: Planner is the Phase 2 orchestration entry point for context propagation.
Dependencies: pydantic.
Future extension: User Q&A loop for missing_information fields.
"""

from pydantic import BaseModel, Field


class ProjectClassification(BaseModel):
    project_type: str
    domain: str
    target_audience: str
    delivery_model: str = "saas"


class ComplexityAssessment(BaseModel):
    tier: str
    drivers: list[str] = Field(default_factory=list)
    estimated_effort_band: str = "medium"


class DomainAnalysis(BaseModel):
    industry: str
    regulatory_notes: list[str] = Field(default_factory=list)
    integration_landscape: list[str] = Field(default_factory=list)


class ConsultationPlan(BaseModel):
    objectives: list[str]
    phases: list[str]
    deliverables: list[str]
    constraints: list[str] = Field(default_factory=list)


class SharedContextPackage(BaseModel):
    vocabulary: dict[str, str] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)
    technical_constraints: list[str] = Field(default_factory=list)
    nfr_hints: list[str] = Field(default_factory=list)
    glossary: dict[str, str] = Field(default_factory=dict)


class PlannerOutput(BaseModel):
    project_classification: ProjectClassification
    complexity_assessment: ComplexityAssessment
    domain_analysis: DomainAnalysis
    consultation_plan: ConsultationPlan
    shared_context: SharedContextPackage
    missing_information: list[str] = Field(default_factory=list)
    planning_metadata: dict = Field(default_factory=dict)
