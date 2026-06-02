"""
CONSULTAI CTO Review Output Schema
==================================
Purpose: Contract for final review, contradictions, and risk assessment.
Why it exists: CTO agent synthesizes all prior agent outputs for quality gate.
Dependencies: pydantic.
Future extension: Severity scoring; auto-remediation suggestions.
"""

from pydantic import BaseModel, Field


class ReviewIssue(BaseModel):
    category: str
    description: str
    severity: str = "medium"
    affected_agents: list[str] = Field(default_factory=list)


class CTOReviewOutput(BaseModel):
    review_summary: str
    contradictions: list[ReviewIssue]
    missing_requirements: list[ReviewIssue]
    recommendations: list[str]
    risk_assessment: str
    overall_readiness: str = "needs_revision"
