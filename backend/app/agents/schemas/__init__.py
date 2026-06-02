"""
CONSULTAI Agent Output Schemas
==============================
Purpose: Pydantic models defining structured agent deliverables.
Why it exists: Validates stub/LLM outputs before persistence and CTO review.
Dependencies: pydantic.
Future extension: JSON Schema export for OpenAPI; cross-agent reference types.
"""

from app.agents.schemas.business_analyst import BusinessAnalystOutput
from app.agents.schemas.cto_review import CTOReviewOutput
from app.agents.schemas.system_architect import SystemArchitectOutput

__all__ = ["BusinessAnalystOutput", "SystemArchitectOutput", "CTOReviewOutput"]
