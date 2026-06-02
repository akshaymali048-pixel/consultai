"""
Phase 1.5 migration: run_jobs, run_events, llm_usage, cancel_requested_at
Purpose: Production hardening schema per PHASE1_5_DESIGN.md
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "002_phase15"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    job_status = postgresql.ENUM(
        "pending",
        "processing",
        "completed",
        "failed",
        "dead_letter",
        "cancelled",
        name="job_status",
        create_type=True,
    )

    op.add_column(
        "consultation_runs",
        sa.Column("cancel_requested_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "run_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("consultation_runs.id", ondelete="CASCADE")),
        sa.Column("status", job_status, nullable=False, server_default="pending"),
        sa.Column("attempt_count", sa.SmallInteger(), server_default="0"),
        sa.Column("max_attempts", sa.SmallInteger(), server_default="5"),
        sa.Column("locked_by", sa.String(100), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("visibility_timeout_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("run_id", name="uq_run_jobs_run_id"),
    )
    op.create_index("idx_run_jobs_claim", "run_jobs", ["status", "created_at"])

    op.create_table(
        "run_events",
        sa.Column("id", sa.BigInteger(), autoincrement=True, primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("consultation_runs.id", ondelete="CASCADE")),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload", postgresql.JSONB(), server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_run_events_run_id", "run_events", ["run_id", "id"])

    op.create_table(
        "llm_usage",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE")),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("consultation_runs.id", ondelete="CASCADE")),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_executions.id", ondelete="CASCADE")),
        sa.Column("agent_type", postgresql.ENUM(name="agent_type", create_type=False), nullable=False),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("model_name", sa.String(100), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), server_default="0"),
        sa.Column("total_tokens", sa.Integer(), server_default="0"),
        sa.Column("estimated_cost_usd", sa.Numeric(12, 6), server_default="0"),
        sa.Column("execution_time_ms", sa.Integer(), server_default="0"),
        sa.Column("attempt_number", sa.SmallInteger(), server_default="0"),
        sa.Column("metadata", postgresql.JSONB(), server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("execution_id", "attempt_number", name="uq_llm_usage_execution_attempt"),
    )
    op.create_index("idx_llm_usage_workspace_time", "llm_usage", ["workspace_id", "created_at"])
    op.create_index("idx_llm_usage_run", "llm_usage", ["run_id"])


def downgrade() -> None:
    op.drop_table("llm_usage")
    op.drop_table("run_events")
    op.drop_table("run_jobs")
    op.drop_column("consultation_runs", "cancel_requested_at")
    op.execute("DROP TYPE IF EXISTS job_status")
