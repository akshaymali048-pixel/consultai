"""QA Lead agent output schema (Sprint 4B v2)."""

from pydantic import BaseModel, Field

from app.agents.schemas.delivery import DeliveryPhase


class AcceptanceMatrixRow(BaseModel):
    story_id: str
    criterion: str
    test_level: str
    priority: str = "medium"


class TestCase(BaseModel):
    id: str
    title: str
    category: str
    steps: list[str] = Field(default_factory=list)
    expected_result: str
    related_story_ids: list[str] = Field(default_factory=list)


class RiskItem(BaseModel):
    id: str
    description: str
    severity: str
    likelihood: str


class PerformanceTestStrategy(BaseModel):
    summary: str
    targets: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)


class QALeadOutput(BaseModel):
    test_strategy_summary: str
    acceptance_test_matrix: list[AcceptanceMatrixRow] = Field(default_factory=list)
    functional_test_cases: list[TestCase] = Field(default_factory=list)
    integration_test_cases: list[TestCase] = Field(default_factory=list)
    security_test_cases: list[TestCase] = Field(default_factory=list)
    performance_test_strategy: PerformanceTestStrategy
    qa_roadmap: list[DeliveryPhase] = Field(default_factory=list)
    risks: list[RiskItem] = Field(default_factory=list)
