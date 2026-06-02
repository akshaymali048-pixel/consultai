"""
Phase 2 migration: planner agent_type and extended artifact_type enum values.
Purpose: PostgreSQL enum extensions per PHASE2_DESIGN.md.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "003_phase2"
down_revision: Union[str, None] = "002_phase15"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

AGENT_TYPE_NEW = "planner"

ARTIFACT_TYPES_NEW = [
    "consultation_plan",
    "shared_context",
    "infrastructure_plan",
    "backend_architecture",
    "frontend_design",
    "screen_hierarchy",
    "component_architecture",
    "test_plan",
    "risk_matrix",
    "test_cases",
    "delivery_timeline",
    "resource_estimates",
    "cto_risk_assessment",
    "final_recommendations",
    "consultation_package",
]


def upgrade() -> None:
    op.execute(f"ALTER TYPE agent_type ADD VALUE IF NOT EXISTS '{AGENT_TYPE_NEW}'")
    for value in ARTIFACT_TYPES_NEW:
        op.execute(f"ALTER TYPE artifact_type ADD VALUE IF NOT EXISTS '{value}'")


def downgrade() -> None:
    # PostgreSQL does not support removing enum values safely; no-op.
    pass
