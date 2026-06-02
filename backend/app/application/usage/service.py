"""
CONSULTAI Usage Service
=======================
Purpose: Record and aggregate LLM usage/cost per execution, run, and workspace.
Why it exists: Phase 1.5 cost tracking before Phase 2 LLM billing.
Dependencies: LLMUsageModel, CostCalculator, UsageRecord.
Future extension: Stripe metered billing; budget enforcement.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.domain.enums import AgentType
from app.domain.usage import UsageRecord, UsageSummary
from app.infrastructure.llm.cost_calculator import CostCalculator
from app.infrastructure.persistence.models import LLMUsageModel


class UsageService:
    """LLM usage recording and reporting."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._calculator = CostCalculator()
        self._settings = get_settings()

    def record_usage(
        self,
        *,
        workspace_id: UUID,
        project_id: UUID,
        run_id: UUID,
        execution_id: UUID,
        agent_type: AgentType,
        usage: UsageRecord,
        attempt_number: int = 0,
    ) -> None:
        if not self._settings.usage_tracking_enabled:
            return
        cost = self._calculator.estimate_cost_usd(
            usage.provider,
            usage.model_name,
            usage.prompt_tokens,
            usage.completion_tokens,
        )
        row = LLMUsageModel(
            workspace_id=workspace_id,
            project_id=project_id,
            run_id=run_id,
            execution_id=execution_id,
            agent_type=agent_type,
            provider=usage.provider,
            model_name=usage.model_name,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            total_tokens=usage.total_tokens,
            estimated_cost_usd=cost,
            execution_time_ms=usage.execution_time_ms,
            attempt_number=attempt_number,
            metadata_=usage.metadata,
        )
        self._db.add(row)
        self._db.flush()

    def get_run_usage(self, run_id: UUID) -> dict:
        rows = list(
            self._db.scalars(select(LLMUsageModel).where(LLMUsageModel.run_id == run_id)).all()
        )
        total_cost = sum((r.estimated_cost_usd for r in rows), Decimal("0"))
        return {
            "run_id": str(run_id),
            "total_prompt_tokens": sum(r.prompt_tokens for r in rows),
            "total_completion_tokens": sum(r.completion_tokens for r in rows),
            "total_tokens": sum(r.total_tokens for r in rows),
            "estimated_cost_usd": str(total_cost),
            "agents": [
                {
                    "agent_type": r.agent_type.value,
                    "provider": r.provider,
                    "model_name": r.model_name,
                    "prompt_tokens": r.prompt_tokens,
                    "completion_tokens": r.completion_tokens,
                    "total_tokens": r.total_tokens,
                    "estimated_cost_usd": str(r.estimated_cost_usd),
                    "execution_time_ms": r.execution_time_ms,
                    "attempt_number": r.attempt_number,
                }
                for r in rows
            ],
        }

    def get_workspace_usage(self, workspace_id: UUID, from_dt: datetime | None, to_dt: datetime | None) -> dict:
        stmt = select(
            func.coalesce(func.sum(LLMUsageModel.prompt_tokens), 0),
            func.coalesce(func.sum(LLMUsageModel.completion_tokens), 0),
            func.coalesce(func.sum(LLMUsageModel.total_tokens), 0),
            func.coalesce(func.sum(LLMUsageModel.estimated_cost_usd), 0),
            func.count(LLMUsageModel.id),
        ).where(LLMUsageModel.workspace_id == workspace_id)
        if from_dt:
            stmt = stmt.where(LLMUsageModel.created_at >= from_dt)
        if to_dt:
            stmt = stmt.where(LLMUsageModel.created_at <= to_dt)
        row = self._db.execute(stmt).one()
        return {
            "workspace_id": str(workspace_id),
            "from": from_dt.isoformat() if from_dt else None,
            "to": to_dt.isoformat() if to_dt else None,
            "total_prompt_tokens": int(row[0]),
            "total_completion_tokens": int(row[1]),
            "total_tokens": int(row[2]),
            "estimated_cost_usd": str(row[3]),
            "record_count": int(row[4]),
        }

    def get_workspace_daily(self, workspace_id: UUID, days: int = 30) -> list[dict]:
        since = datetime.now(UTC) - timedelta(days=days)
        day_expr = func.date(LLMUsageModel.created_at)
        rows = self._db.execute(
            select(
                day_expr.label("day"),
                func.sum(LLMUsageModel.total_tokens),
                func.sum(LLMUsageModel.estimated_cost_usd),
            )
            .where(LLMUsageModel.workspace_id == workspace_id, LLMUsageModel.created_at >= since)
            .group_by(day_expr)
            .order_by(day_expr)
        ).all()
        return [
            {"date": r[0].date().isoformat() if r[0] else None, "total_tokens": int(r[1]), "estimated_cost_usd": str(r[2])}
            for r in rows
        ]

    def get_workspace_usage_by_model(
        self, workspace_id: UUID, from_dt: datetime | None, to_dt: datetime | None
    ) -> dict:
        stmt = (
            select(
                LLMUsageModel.provider,
                LLMUsageModel.model_name,
                func.count(LLMUsageModel.id),
                func.sum(LLMUsageModel.total_tokens),
                func.sum(LLMUsageModel.estimated_cost_usd),
            )
            .where(LLMUsageModel.workspace_id == workspace_id)
            .group_by(LLMUsageModel.provider, LLMUsageModel.model_name)
        )
        if from_dt:
            stmt = stmt.where(LLMUsageModel.created_at >= from_dt)
        if to_dt:
            stmt = stmt.where(LLMUsageModel.created_at <= to_dt)
        rows = self._db.execute(stmt).all()
        return {
            "workspace_id": str(workspace_id),
            "models": [
                {
                    "provider": r[0],
                    "model_name": r[1],
                    "invocations": int(r[2]),
                    "total_tokens": int(r[3] or 0),
                    "estimated_cost_usd": str(r[4] or 0),
                }
                for r in rows
            ],
        }

    def get_workspace_usage_by_agent(
        self, workspace_id: UUID, from_dt: datetime | None, to_dt: datetime | None
    ) -> dict:
        stmt = (
            select(
                LLMUsageModel.agent_type,
                func.count(LLMUsageModel.id),
                func.sum(LLMUsageModel.total_tokens),
                func.sum(LLMUsageModel.estimated_cost_usd),
                func.avg(LLMUsageModel.execution_time_ms),
            )
            .where(LLMUsageModel.workspace_id == workspace_id)
            .group_by(LLMUsageModel.agent_type)
        )
        if from_dt:
            stmt = stmt.where(LLMUsageModel.created_at >= from_dt)
        if to_dt:
            stmt = stmt.where(LLMUsageModel.created_at <= to_dt)
        rows = self._db.execute(stmt).all()
        return {
            "workspace_id": str(workspace_id),
            "agents": [
                {
                    "agent_type": r[0].value,
                    "invocations": int(r[1]),
                    "total_tokens": int(r[2] or 0),
                    "estimated_cost_usd": str(r[3] or 0),
                    "avg_execution_time_ms": int(r[4] or 0),
                }
                for r in rows
            ],
        }
