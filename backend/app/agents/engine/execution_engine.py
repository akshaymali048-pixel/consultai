"""
CONSULTAI Consultation Execution Engine (Phase 1.5 + 2)
=====================================================
Purpose: Orchestrate LangGraph with checkpointing, cancel, retry, usage, and events.
Why it exists: Production-hardened run execution; Phase 2 multi-agent pipeline.
Dependencies: LangGraph, repositories, JobRepository, UsageService, RunEventPublisher.
Future extension: True parallel LangGraph branches; LLM streaming chunks.
"""

import time
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.checkpointing import get_checkpointer
from app.agents.graph.phase1_graph import build_phase1_graph
from app.agents.graph.phase2_discovery_graph import build_phase2_discovery_graph
from app.agents.graph.phase2_graph import build_phase2_graph
from app.agents.graph.phase2_implementation_graph import build_phase2_implementation_graph
from app.agents.interfaces.base_agent import AgentContext
from app.agents.registry import get_agent
from app.agents.state.consultation_state import ConsultationState
from app.application.usage.service import UsageService
from app.config.logging import get_logger
from app.config.settings import get_settings
from app.domain.enums import (
    GRAPH_VERSION_DISCOVERY,
    GRAPH_VERSION_IMPLEMENTATION,
    GRAPH_VERSION_PHASE1,
    GRAPH_VERSION_PHASE2,
    PHASE2_IMPLEMENTATION_AGENT_SEQUENCE,
    AgentType,
    ArtifactType,
    ExecutionStatus,
    RunStatus,
)
from app.domain.usage import UsageRecord
from app.infrastructure.jobs.job_repository import JobRepository
from app.infrastructure.persistence.models import AgentArtifactModel, AgentExecutionModel
from app.infrastructure.persistence.repositories import ProjectRepository, RunRepository
from app.infrastructure.redis.events import RunEventPublisher

logger = get_logger(__name__)

PHASE1_AGENTS = [
    AgentType.BUSINESS_ANALYST,
    AgentType.SYSTEM_ARCHITECT,
    AgentType.CTO_REVIEW,
]

PHASE2_AGENTS = [
    AgentType.PLANNER,
    AgentType.BUSINESS_ANALYST,
    AgentType.SYSTEM_ARCHITECT,
    AgentType.BACKEND_LEAD,
    AgentType.FRONTEND_LEAD,
    AgentType.QA_LEAD,
    AgentType.PROJECT_MANAGER,
    AgentType.CTO_REVIEW,
]

PHASE2_PARALLEL_AGENTS = [
    AgentType.BACKEND_LEAD,
    AgentType.FRONTEND_LEAD,
    AgentType.QA_LEAD,
]

STATE_OUTPUT_KEYS = {
    AgentType.PLANNER: "planner_output",
    AgentType.BUSINESS_ANALYST: "ba_output",
    AgentType.SYSTEM_ARCHITECT: "architect_output",
    AgentType.BACKEND_LEAD: "backend_output",
    AgentType.FRONTEND_LEAD: "frontend_output",
    AgentType.QA_LEAD: "qa_output",
    AgentType.PROJECT_MANAGER: "pm_output",
    AgentType.CTO_REVIEW: "cto_output",
}

CRITICAL_AGENTS = {AgentType.PLANNER.value, AgentType.BUSINESS_ANALYST.value}

DISCOVERY_PACKAGE_SECTIONS = [
    ArtifactType.CONSULTATION_PLAN,
    ArtifactType.BRD,
    ArtifactType.ARCHITECTURE_DOC,
]

PACKAGE_SECTIONS = [
    ArtifactType.CONSULTATION_PLAN,
    ArtifactType.BRD,
    ArtifactType.USER_STORIES,
    ArtifactType.ARCHITECTURE_DOC,
    ArtifactType.DATABASE_SCHEMA,
    ArtifactType.API_SPEC,
    ArtifactType.FRONTEND_DESIGN,
    ArtifactType.TEST_STRATEGY,
    ArtifactType.SPRINT_PLAN,
    ArtifactType.CTO_REVIEW,
]

PHASE2_DISCOVERY_AGENTS = [
    AgentType.PLANNER,
    AgentType.BUSINESS_ANALYST,
    AgentType.SYSTEM_ARCHITECT,
]

IMPLEMENTATION_PACKAGE_SECTIONS = [
    ArtifactType.CONSULTATION_PLAN,
    ArtifactType.BRD,
    ArtifactType.USER_STORIES,
    ArtifactType.ARCHITECTURE_DOC,
    ArtifactType.DATABASE_SCHEMA,
    ArtifactType.API_SPEC,
    ArtifactType.SERVICE_DESIGN,
    ArtifactType.DOMAIN_MODELS,
    ArtifactType.REPO_STRUCTURE,
    ArtifactType.MIGRATION_PLAN,
    ArtifactType.BACKEND_ROADMAP,
    ArtifactType.PAGE_INVENTORY,
    ArtifactType.USER_FLOWS,
    ArtifactType.COMPONENT_ARCHITECTURE,
    ArtifactType.STATE_STRATEGY,
    ArtifactType.API_CONSUMPTION_PLAN,
    ArtifactType.FRONTEND_ROADMAP,
    ArtifactType.ACCEPTANCE_MATRIX,
    ArtifactType.FUNCTIONAL_TESTS,
    ArtifactType.INTEGRATION_TESTS,
    ArtifactType.SECURITY_TESTS,
    ArtifactType.PERFORMANCE_STRATEGY,
    ArtifactType.QA_ROADMAP,
    ArtifactType.SPRINT_PLAN,
    ArtifactType.DELIVERY_TIMELINE,
    ArtifactType.RESOURCE_ESTIMATES,
    ArtifactType.CTO_REVIEW,
    ArtifactType.CTO_RISK_ASSESSMENT,
    ArtifactType.FINAL_RECOMMENDATIONS,
]


class ConsultationExecutionEngine:
    """Runs the consultation LangGraph for a single run_id."""

    def __init__(self, db: Session, worker_id: str | None = None) -> None:
        self._db = db
        self._runs = RunRepository(db)
        self._projects = ProjectRepository(db)
        self._jobs = JobRepository(db, worker_id or get_settings().worker_id)
        self._settings = get_settings()
        self._events = RunEventPublisher(db)
        self._usage = UsageService(db)

    def execute(self, run_id: UUID, job=None) -> None:
        run = self._runs.get_by_id(run_id)
        if not run:
            logger.error("run_not_found", run_id=str(run_id))
            return

        if job is None:
            job = self._jobs.get_by_run_id(run_id)

        project = self._projects.get_by_id(run.project_id)
        if not project:
            self._finalize_failed(run, job, "Project not found")
            return

        if self._is_cancelled(run):
            self._finalize_cancelled(run, job)
            return

        graph_version = run.graph_version or GRAPH_VERSION_PHASE1

        try:
            self._runs.update_status(run, RunStatus.RUNNING)
            self._db.commit()
            self._publish(run_id, "run_started", {"run_id": str(run_id), "project_id": str(run.project_id)})

            config = {"configurable": {"thread_id": str(run_id)}}
            checkpointer = get_checkpointer()
            handlers = self._build_handlers(
                run_id, run.config or {}, project.workspace_id, project.id, graph_version
            )
            if graph_version == GRAPH_VERSION_PHASE2:
                graph = build_phase2_graph(handlers)
            elif graph_version == GRAPH_VERSION_IMPLEMENTATION:
                graph = build_phase2_implementation_graph(handlers)
            elif graph_version == GRAPH_VERSION_DISCOVERY:
                graph = build_phase2_discovery_graph(handlers)
            else:
                graph = build_phase1_graph(handlers)
            compiled = graph.compile(checkpointer=checkpointer)

            existing = None
            try:
                existing = compiled.get_state(config)
            except Exception:
                existing = None

            if existing and existing.values:
                final_state = compiled.invoke(None, config=config)
            else:
                initial_state: ConsultationState = {
                    "run_id": str(run_id),
                    "project_id": str(run.project_id),
                    "workspace_id": str(project.workspace_id),
                    "product_idea": project.product_idea,
                    "title": project.title,
                    "phase": run.phase,
                    "graph_version": graph_version,
                    "errors": [],
                    "messages": [],
                }
                final_state = compiled.invoke(initial_state, config=config)

            run = self._runs.get_by_id(run_id)
            if self._is_cancelled(run):
                self._finalize_cancelled(run, job)
                return

            status = self._resolve_final_status(final_state, graph_version)
            if status == RunStatus.FAILED:
                self._runs.update_status(run, RunStatus.FAILED, str(final_state.get("errors")))
                self._publish(run_id, "run_failed", {"run_id": str(run_id), "errors": final_state.get("errors")})
            elif status == RunStatus.PARTIAL:
                self._runs.update_status(run, RunStatus.PARTIAL, str(final_state.get("errors")))
                self._publish(run_id, "run_completed", {"run_id": str(run_id), "status": "partial"})
            else:
                self._runs.update_status(run, RunStatus.COMPLETED)
                self._publish(run_id, "run_completed", {"run_id": str(run_id), "status": "completed"})

            if job:
                self._jobs.mark_completed(job)
            self._db.commit()

        except Exception as exc:
            logger.exception("run_execution_failed", run_id=str(run_id))
            self._db.rollback()
            run = self._runs.get_by_id(run_id)
            job = self._jobs.get_by_run_id(run_id)
            if job:
                self._jobs.mark_failed(job, str(exc))
            if run:
                self._runs.update_status(run, RunStatus.FAILED, str(exc))
                self._publish(run_id, "run_failed", {"run_id": str(run_id), "error": str(exc)})
            self._db.commit()

    def _resolve_final_status(self, final_state: dict, graph_version: str) -> RunStatus:
        errors = final_state.get("errors") or []
        if not errors:
            return RunStatus.COMPLETED
        if graph_version in (GRAPH_VERSION_PHASE2, GRAPH_VERSION_DISCOVERY, GRAPH_VERSION_IMPLEMENTATION):
            if any(e.get("agent") in CRITICAL_AGENTS for e in errors):
                return RunStatus.FAILED
            return RunStatus.PARTIAL
        return RunStatus.PARTIAL

    def _is_cancelled(self, run) -> bool:
        return run.cancel_requested_at is not None or run.status == RunStatus.CANCELLED

    def _finalize_cancelled(self, run, job) -> None:
        self._runs.update_status(run, RunStatus.CANCELLED)
        executions = self._runs.get_executions(run.id)
        for ex in executions:
            if ex.status == ExecutionStatus.PENDING:
                ex.status = ExecutionStatus.SKIPPED
        if job:
            self._jobs.mark_completed(job)
        self._publish(run.id, "run_cancelled", {"run_id": str(run.id)})
        self._db.commit()

    def _finalize_failed(self, run, job, error: str) -> None:
        self._runs.update_status(run, RunStatus.FAILED, error)
        if job:
            self._jobs.mark_failed(job, error, retry=False)
        self._publish(run.id, "run_failed", {"run_id": str(run.id), "error": error})
        self._db.commit()

    def _build_handlers(
        self,
        run_id: UUID,
        config: dict,
        workspace_id: UUID,
        project_id: UUID,
        graph_version: str,
    ) -> dict[str, Any]:
        def ingest(state: ConsultationState) -> dict:
            return {"current_agent": "ingest"}

        def finalize(state: ConsultationState) -> dict:
            return {"current_agent": None}

        def finalize_package(state: ConsultationState) -> dict:
            self._build_consultation_package(run_id, graph_version)
            missing = self._missing_package_sections(run_id, graph_version)
            self._publish(
                run_id,
                "package_ready",
                {"run_id": str(run_id), "missing_sections": missing, "package_ready": len(missing) == 0},
            )
            return {"current_agent": None}

        def finalize_discovery(state: ConsultationState) -> dict:
            self._build_consultation_package(run_id, GRAPH_VERSION_DISCOVERY)
            missing = self._missing_package_sections(run_id, GRAPH_VERSION_DISCOVERY)
            self._publish(
                run_id,
                "package_ready",
                {
                    "run_id": str(run_id),
                    "missing_sections": missing,
                    "package_ready": len(missing) == 0,
                    "discovery_phase": True,
                },
            )
            return {"current_agent": None}

        def finalize_implementation(state: ConsultationState) -> dict:
            self._build_consultation_package(run_id, GRAPH_VERSION_IMPLEMENTATION)
            missing = self._missing_package_sections(run_id, GRAPH_VERSION_IMPLEMENTATION)
            self._publish(
                run_id,
                "package_ready",
                {
                    "run_id": str(run_id),
                    "missing_sections": missing,
                    "package_ready": len(missing) == 0,
                    "implementation_phase": True,
                },
            )
            return {"current_agent": None}

        def parallel_specialists(state: ConsultationState) -> dict:
            self._publish(
                run_id,
                "parallel_started",
                {"agents": [a.value for a in PHASE2_PARALLEL_AGENTS]},
            )
            updates: dict[str, Any] = {}
            failed = 0
            for agent_type in PHASE2_PARALLEL_AGENTS:
                result = self._run_agent_node(
                    run_id, agent_type, {**state, **updates}, config, workspace_id, project_id
                )
                updates.update(result)
                if result.get("errors"):
                    failed += 1
            self._publish(
                run_id,
                "parallel_completed",
                {"succeeded": len(PHASE2_PARALLEL_AGENTS) - failed, "failed": failed},
            )
            return updates

        def join_specialists(state: ConsultationState) -> dict:
            return {"current_agent": "join_specialists"}

        handlers: dict[str, Any] = {"ingest": ingest, "finalize": finalize}
        if graph_version == GRAPH_VERSION_PHASE2:
            handlers["finalize_package"] = finalize_package
            handlers["parallel_specialists"] = parallel_specialists
            handlers["join_specialists"] = join_specialists
            agent_list = PHASE2_AGENTS
        elif graph_version == GRAPH_VERSION_DISCOVERY:
            handlers["finalize_discovery"] = finalize_discovery
            agent_list = PHASE2_DISCOVERY_AGENTS
        elif graph_version == GRAPH_VERSION_IMPLEMENTATION:
            handlers["finalize_implementation"] = finalize_implementation
            handlers["parallel_specialists"] = parallel_specialists
            handlers["join_specialists"] = join_specialists
            agent_list = [
                a
                for a in PHASE2_IMPLEMENTATION_AGENT_SEQUENCE
                if a not in PHASE2_PARALLEL_AGENTS
            ]
        else:
            agent_list = PHASE1_AGENTS

        for agent_type in agent_list:
            handlers[agent_type.value] = self._make_agent_handler(
                run_id, agent_type, config, workspace_id, project_id
            )
        return handlers

    def _make_agent_handler(
        self, run_id: UUID, agent_type: AgentType, config: dict, workspace_id: UUID, project_id: UUID
    ):
        def handler(state: ConsultationState) -> dict:
            run = self._runs.get_by_id(run_id)
            if run and self._is_cancelled(run):
                return {"errors": state.get("errors", [])}
            if agent_type == AgentType.PLANNER:
                result = self._run_agent_node(run_id, agent_type, state, config, workspace_id, project_id)
                if result.get("planner_output") and not result.get("errors"):
                    self._publish(
                        run_id,
                        "planner_completed",
                        {
                            "classification": result["planner_output"].get("project_classification"),
                            "complexity": result["planner_output"].get("complexity_assessment"),
                        },
                    )
                return result
            return self._run_agent_node(run_id, agent_type, state, config, workspace_id, project_id)

        return handler

    def _build_upstream(self, agent_type: AgentType, state: ConsultationState) -> dict[str, Any]:
        upstream: dict[str, Any] = {}
        if state.get("planner_output"):
            upstream["planner"] = state["planner_output"]
        if state.get("ba_output"):
            upstream["business_analyst"] = state["ba_output"]
        if state.get("architect_output"):
            upstream["system_architect"] = state["architect_output"]
        if state.get("backend_output"):
            upstream["backend_lead"] = state["backend_output"]
        if state.get("frontend_output"):
            upstream["frontend_lead"] = state["frontend_output"]
        if state.get("qa_output"):
            upstream["qa_lead"] = state["qa_output"]
        if state.get("pm_output"):
            upstream["project_manager"] = state["pm_output"]

        if agent_type == AgentType.BUSINESS_ANALYST and state.get("planner_output"):
            upstream["planner"] = state["planner_output"]
        elif agent_type == AgentType.SYSTEM_ARCHITECT:
            if state.get("ba_output"):
                upstream["business_analyst"] = state["ba_output"]
        elif agent_type == AgentType.CTO_REVIEW:
            for key in ("ba_output", "architect_output", "backend_output", "frontend_output", "qa_output", "pm_output"):
                if state.get(key):
                    upstream[key.replace("_output", "")] = state[key]
        return upstream

    def _run_agent_node(
        self,
        run_id: UUID,
        agent_type: AgentType,
        state: ConsultationState,
        config: dict,
        workspace_id: UUID,
        project_id: UUID,
    ) -> dict:
        execution = self._runs.get_execution_by_agent(run_id, agent_type)
        if not execution:
            return {"errors": state.get("errors", []) + [{"agent": agent_type.value, "error": "missing execution"}]}

        backoff = self._settings.agent_retry_backoff_seconds
        last_error: Exception | None = None

        for attempt in range(execution.max_retries + 1):
            if attempt > 0:
                execution.status = ExecutionStatus.RETRYING
                execution.retry_count = attempt
                wait = backoff[min(attempt, len(backoff) - 1)]
                time.sleep(wait)

            execution.status = ExecutionStatus.RUNNING
            execution.started_at = datetime.now(UTC)
            self._db.flush()
            self._publish(
                run_id,
                "agent_started",
                {"agent_type": agent_type.value, "execution_id": str(execution.id), "attempt": attempt},
            )

            upstream = self._build_upstream(agent_type, state)
            ctx = AgentContext(
                run_id=str(run_id),
                project_id=state["project_id"],
                workspace_id=state["workspace_id"],
                product_idea=state["product_idea"],
                title=state["title"],
                upstream_outputs=upstream,
                config=config,
            )

            started = time.perf_counter()
            try:
                agent = get_agent(agent_type, self._settings.agent_execution_mode)
                result = agent.execute(ctx)
                elapsed_ms = int((time.perf_counter() - started) * 1000)

                if self._settings.agent_execution_mode == "llm":
                    provider = str(
                        (result.token_usage or {}).get("provider")
                        or config.get("llm_provider")
                        or self._settings.default_llm_provider
                    )
                    model_name = str(
                        (result.token_usage or {}).get("model_name")
                        or config.get("llm_model")
                        or self._settings.google_model
                    )
                else:
                    provider = "stub"
                    model_name = "stub-v1"
                usage = UsageRecord(
                    provider=provider,
                    model_name=model_name,
                    prompt_tokens=result.token_usage.get("prompt_tokens", 0) if result.token_usage else 0,
                    completion_tokens=result.token_usage.get("completion_tokens", 0) if result.token_usage else 0,
                    execution_time_ms=elapsed_ms,
                    metadata={"mode": self._settings.agent_execution_mode},
                )
                self._usage.record_usage(
                    workspace_id=workspace_id,
                    project_id=project_id,
                    run_id=run_id,
                    execution_id=execution.id,
                    agent_type=agent_type,
                    usage=usage,
                    attempt_number=attempt,
                )
                execution.token_usage = usage.model_dump()

                execution.status = ExecutionStatus.COMPLETED
                execution.output_payload = result.output
                execution.completed_at = datetime.now(UTC)
                self._persist_artifacts(execution, result.artifacts)
                self._emit_agent_chunks(run_id, agent_type, result.artifacts)
                self._publish(
                    run_id,
                    "agent_completed",
                    {"agent_type": agent_type.value, "execution_id": str(execution.id)},
                )
                key = STATE_OUTPUT_KEYS.get(agent_type)
                update: dict[str, Any] = {"current_agent": agent_type.value}
                if key:
                    update[key] = result.output
                return update

            except Exception as exc:
                last_error = exc
                execution.error_message = str(exc)
                if attempt >= execution.max_retries:
                    execution.status = ExecutionStatus.FAILED
                    self._publish(
                        run_id,
                        "agent_failed",
                        {"agent_type": agent_type.value, "error": str(exc), "retryable": False},
                    )
                    errors = list(state.get("errors", []))
                    errors.append({"agent": agent_type.value, "error": str(exc)})
                    return {"errors": errors}

        if last_error:
            errors = list(state.get("errors", []))
            errors.append({"agent": agent_type.value, "error": str(last_error)})
            return {"errors": errors}
        return {"errors": state.get("errors", [])}

    def _package_sections_for(self, graph_version: str) -> list[ArtifactType]:
        if graph_version == GRAPH_VERSION_DISCOVERY:
            return DISCOVERY_PACKAGE_SECTIONS
        if graph_version == GRAPH_VERSION_IMPLEMENTATION:
            return IMPLEMENTATION_PACKAGE_SECTIONS
        return PACKAGE_SECTIONS

    def _package_anchor_agent(self, graph_version: str) -> AgentType:
        if graph_version == GRAPH_VERSION_DISCOVERY:
            return AgentType.SYSTEM_ARCHITECT
        if graph_version == GRAPH_VERSION_IMPLEMENTATION:
            return AgentType.QA_LEAD
        return AgentType.CTO_REVIEW

    def _build_consultation_package(self, run_id: UUID, graph_version: str) -> None:
        executions = self._runs.get_executions(run_id)
        manifest: list[dict] = []
        for ex in executions:
            arts = list(
                self._db.scalars(
                    select(AgentArtifactModel).where(AgentArtifactModel.execution_id == ex.id)
                ).all()
            )
            for art in arts:
                manifest.append(
                    {
                        "artifact_id": str(art.id),
                        "artifact_type": art.artifact_type.value,
                        "title": art.title,
                        "version": art.version,
                        "execution_id": str(ex.id),
                        "agent_type": ex.agent_type.value,
                    }
                )
        anchor = self._runs.get_execution_by_agent(run_id, self._package_anchor_agent(graph_version))
        if not anchor:
            return
        sections = self._package_sections_for(graph_version)
        existing = self._db.scalar(
            select(AgentArtifactModel).where(
                AgentArtifactModel.execution_id == anchor.id,
                AgentArtifactModel.artifact_type == ArtifactType.CONSULTATION_PACKAGE,
            )
        )
        if graph_version == GRAPH_VERSION_DISCOVERY:
            title = "Discovery Consultation Package"
        elif graph_version == GRAPH_VERSION_IMPLEMENTATION:
            title = "Implementation Consultation Package"
        else:
            title = "Final Consultation Package"
        payload = {
            "artifact_type": ArtifactType.CONSULTATION_PACKAGE.value,
            "title": title,
            "content_markdown": f"# {title}\n\n{len(manifest)} artifacts generated.",
            "structured_data": {"sections": [s.value for s in sections], "manifest": manifest},
        }
        if existing:
            existing.structured_data = payload["structured_data"]
            existing.content_markdown = payload["content_markdown"]
            existing.version += 1
        else:
            self._db.add(
                AgentArtifactModel(
                    execution_id=anchor.id,
                    artifact_type=ArtifactType.CONSULTATION_PACKAGE,
                    title=payload["title"],
                    content_markdown=payload["content_markdown"],
                    structured_data=payload["structured_data"],
                )
            )
        self._db.flush()

    def _missing_package_sections(self, run_id: UUID, graph_version: str) -> list[str]:
        found: set[str] = set()
        for ex in self._runs.get_executions(run_id):
            arts = self._db.scalars(
                select(AgentArtifactModel).where(AgentArtifactModel.execution_id == ex.id)
            ).all()
            for art in arts:
                found.add(art.artifact_type.value)
        return [s.value for s in self._package_sections_for(graph_version) if s.value not in found]

    def _emit_agent_chunks(self, run_id: UUID, agent_type: AgentType, artifacts: list[dict]) -> None:
        for art in artifacts:
            content = art.get("content_markdown") or ""
            if not content:
                continue
            parts = content.split("\n\n")
            for i, part in enumerate(parts[:5]):
                self._publish(
                    run_id,
                    "agent_chunk",
                    {"agent_type": agent_type.value, "chunk_index": i, "content": part[:500]},
                )

    def _persist_artifacts(self, execution: AgentExecutionModel, artifacts: list[dict]) -> None:
        for art in artifacts:
            atype = ArtifactType(art["artifact_type"])
            existing = self._db.scalar(
                select(AgentArtifactModel).where(
                    AgentArtifactModel.execution_id == execution.id,
                    AgentArtifactModel.artifact_type == atype,
                )
            )
            if existing:
                existing.title = art["title"]
                existing.content_markdown = art.get("content_markdown")
                existing.structured_data = art.get("structured_data")
                existing.version += 1
            else:
                self._db.add(
                    AgentArtifactModel(
                        execution_id=execution.id,
                        artifact_type=atype,
                        title=art["title"],
                        content_markdown=art.get("content_markdown"),
                        structured_data=art.get("structured_data"),
                    )
                )
        self._db.flush()

    def _publish(self, run_id: UUID, event_type: str, data: dict) -> None:
        """Persist + Redis fan-out; commit so SSE replay sees events while the run is active."""
        self._events.publish(run_id, event_type, data)
        self._db.commit()
