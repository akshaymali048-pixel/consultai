"""Sprint 4B: specialist implementation artifact_type enum values."""

from typing import Sequence, Union

from alembic import op

revision: str = "004_sprint4b"
down_revision: Union[str, None] = "003_phase2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ARTIFACT_TYPES_NEW = [
    "domain_models",
    "repo_structure",
    "migration_plan",
    "backend_roadmap",
    "page_inventory",
    "user_flows",
    "state_strategy",
    "api_consumption_plan",
    "frontend_roadmap",
    "acceptance_matrix",
    "functional_tests",
    "integration_tests",
    "security_tests",
    "performance_strategy",
    "qa_roadmap",
]


def upgrade() -> None:
    for value in ARTIFACT_TYPES_NEW:
        op.execute(f"ALTER TYPE artifact_type ADD VALUE IF NOT EXISTS '{value}'")


def downgrade() -> None:
    pass
