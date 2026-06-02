"""
CONSULTAI Usage Domain Models
=============================
Purpose: Provider-agnostic usage records for cost tracking.
Why it exists: Decouple LLM providers from billing aggregation per COST_TRACKING_DESIGN.
Dependencies: pydantic.
Future extension: Budget caps; currency conversion.
"""

from decimal import Decimal

from pydantic import BaseModel, Field, model_validator


class UsageRecord(BaseModel):
    provider: str
    model_name: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    execution_time_ms: int = 0
    metadata: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def compute_total(self) -> "UsageRecord":
        if self.total_tokens == 0:
            self.total_tokens = self.prompt_tokens + self.completion_tokens
        return self


class UsageSummary(BaseModel):
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: Decimal = Decimal("0")
    agent_count: int = 0
