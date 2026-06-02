#!/usr/bin/env python3
"""
Sprint 4B — Implementation validation gate (Civil Estimation + optional pilots).

Usage (from backend/):
  set OPENAI_API_KEY=sk-...
  set GRAPH_VERSION=v2-phase2-implementation
  set AGENT_EXECUTION_MODE=llm
  python scripts/run_implementation_validation_gate.py

Writes:
  docs/reports/implementation_validation_results.json
  docs/SPRINT4B_IMPLEMENTATION_REPORT.md
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

_BACKEND = Path(__file__).resolve().parents[1]
_REPO = _BACKEND.parent
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))


def _load_repo_dotenv() -> None:
    env_path = _REPO / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key and key not in os.environ:
            os.environ[key] = value


_load_repo_dotenv()

os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("JWT_SECRET_KEY", "sprint4b-gate-ci")
os.environ["AGENT_EXECUTION_MODE"] = "llm"
os.environ["GRAPH_VERSION"] = "v2-phase2-implementation"
os.environ.setdefault("DEFAULT_LLM_PROVIDER", "openai")
os.environ.setdefault("OPENAI_MODEL", "gpt-4o-mini")

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agents.checkpointing import get_checkpointer
from app.agents.engine.execution_engine import ConsultationExecutionEngine, IMPLEMENTATION_PACKAGE_SECTIONS
from app.agents.evaluation.demo_scenarios import DEMO_SCENARIOS
from app.agents.evaluation.openai_scoring import (
    agent_average,
    score_backend_categories,
    score_frontend_categories,
    score_qa_categories,
)
from app.agents.graph.phase2_implementation_graph import build_phase2_implementation_graph
from app.agents.prompts import get_prompt_loader
from app.application.auth.service import AuthService
from app.application.projects.service import ProjectService
from app.application.runs.service import RunService
from app.config.settings import get_settings
from app.domain.enums import AgentType, ArtifactType, RunStatus
from app.infrastructure.jobs.job_repository import JobRepository
from app.infrastructure.persistence.models import AgentArtifactModel, AgentExecutionModel, Base, LLMUsageModel

import app.infrastructure.redis.client as redis_mod

CIVIL_SCENARIO = {
    "id": "civil_estimation",
    "title": "AI-Powered Civil Estimation SaaS for Construction Companies",
    "product_idea": (
        "A B2B SaaS platform for civil engineering and construction companies to produce accurate "
        "project cost estimates using AI. Capabilities include bill-of-quantities (BoQ) import from "
        "PDF/Excel, automated quantity takeoff assistance, regional material and labor rate libraries, "
        "historical bid benchmarking, subcontractor quote comparison, margin and contingency modeling, "
        "multi-currency support, and estimator collaboration workflows. Target users: chief estimators, "
        "quantity surveyors, and project managers. Must support role-based access, audit trails for bid "
        "submissions, integrations with ERP/accounting, and export to standard formats (CSV, PDF). "
        "Non-functional needs: 99.5% uptime, sub-5s estimate recalculation for medium BoQs, SOC2-ready "
        "security, and tenant isolation for multi-branch construction firms."
    ),
    "domain_keywords": ["construction", "estimation", "boq", "civil", "bid", "soc2", "tenant"],
}

IMPLEMENTATION_AGENTS = (
    AgentType.PLANNER,
    AgentType.BUSINESS_ANALYST,
    AgentType.SYSTEM_ARCHITECT,
    AgentType.BACKEND_LEAD,
    AgentType.FRONTEND_LEAD,
    AgentType.QA_LEAD,
)

SPECIALIST_AGENTS = (
    AgentType.BACKEND_LEAD,
    AgentType.FRONTEND_LEAD,
    AgentType.QA_LEAD,
)

REPORTS_DIR = _REPO / "docs" / "reports"
JSON_PATH = REPORTS_DIR / "implementation_validation_results.json"
REPORT_PATH = _REPO / "docs" / "SPRINT4B_IMPLEMENTATION_REPORT.md"


class _FakeRedis:
    def publish(self, *a, **k):
        return 1

    def pubsub(self):
        return self

    def subscribe(self, *a, **k):
        pass

    def get_message(self, *a, **k):
        return None

    def unsubscribe(self, *a, **k):
        pass

    def close(self):
        pass


def _preflight() -> dict:
    get_settings.cache_clear()
    settings = get_settings()
    key = os.environ.get("OPENAI_API_KEY") or (
        settings.openai_api_key.get_secret_value() if settings.openai_api_key else None
    )
    loader = get_prompt_loader()
    prompt_versions = {at.value: loader.load(at).metadata.version for at in IMPLEMENTATION_AGENTS}
    return {
        "api_key_detected": bool(key),
        "provider": "openai",
        "model": os.environ.get("OPENAI_MODEL", settings.openai_model),
        "graph_version": settings.graph_version,
        "execution_mode": settings.agent_execution_mode,
        "prompt_versions": prompt_versions,
    }


def _run_scenario(db, scenario: dict, prompt_versions: dict[str, str]) -> dict:
    get_settings.cache_clear()
    auth = AuthService(db).register(
        f"impl-{scenario['id']}@gate.test",
        "password123",
        "Sprint 4B Gate",
    )
    user_id = UUID(auth["user"]["id"])
    workspace_id = UUID(auth["workspace"]["id"])
    project = ProjectService(db).create_project(
        workspace_id,
        user_id,
        scenario["title"],
        scenario["product_idea"],
    )
    t0 = time.perf_counter()
    run = RunService(db).start_run(UUID(project["id"]), user_id)
    job = JobRepository(db).claim_next()
    ConsultationExecutionEngine(db).execute(UUID(run["id"]), job=job)
    db.commit()
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    run_id = UUID(run["id"])

    executions = list(
        db.scalars(select(AgentExecutionModel).where(AgentExecutionModel.run_id == run_id)).all()
    )
    by_agent = {ex.agent_type: ex for ex in executions}
    missing_agents = [at.value for at in IMPLEMENTATION_AGENTS if at not in by_agent]
    failed_agents = [
        ex.agent_type.value
        for ex in executions
        if ex.agent_type in IMPLEMENTATION_AGENTS and ex.status.value != "completed"
    ]

    def _out(at: AgentType) -> dict:
        ex = by_agent.get(at)
        return (ex.output_payload or {}) if ex and ex.status.value == "completed" else {}

    planner_out = _out(AgentType.PLANNER)
    ba_out = _out(AgentType.BUSINESS_ANALYST)
    arch_out = _out(AgentType.SYSTEM_ARCHITECT)
    be_out = _out(AgentType.BACKEND_LEAD)
    fe_out = _out(AgentType.FRONTEND_LEAD)
    qa_out = _out(AgentType.QA_LEAD)

    usage_rows = list(db.scalars(select(LLMUsageModel).where(LLMUsageModel.run_id == run_id)).all())
    usage_by_agent = {
        r.agent_type.value: {
            "prompt_version": prompt_versions.get(r.agent_type.value),
            "model": r.model_name,
            "provider": r.provider,
            "prompt_tokens": r.prompt_tokens,
            "completion_tokens": r.completion_tokens,
            "total_tokens": r.total_tokens,
            "estimated_cost_usd": str(r.estimated_cost_usd),
            "execution_time_ms": r.execution_time_ms,
        }
        for r in usage_rows
    }

    arts = list(
        db.scalars(
            select(AgentArtifactModel)
            .join(AgentExecutionModel)
            .where(AgentExecutionModel.run_id == run_id)
        ).all()
    )
    found_types = {a.artifact_type for a in arts}
    required_package = set(IMPLEMENTATION_PACKAGE_SECTIONS)
    schema_ok = all(
        ex.status.value == "completed" and ex.output_payload
        for ex in executions
        if ex.agent_type in IMPLEMENTATION_AGENTS
    )
    artifacts_ok = required_package.issubset(found_types)

    be_cat = score_backend_categories(
        be_out, ba=ba_out, architect=arch_out,
        product_idea=scenario["product_idea"], domain_keywords=scenario["domain_keywords"],
    )
    fe_cat = score_frontend_categories(
        fe_out, ba=ba_out,
        product_idea=scenario["product_idea"], domain_keywords=scenario["domain_keywords"],
    )
    qa_cat = score_qa_categories(
        qa_out, ba=ba_out,
        product_idea=scenario["product_idea"], domain_keywords=scenario["domain_keywords"],
    )

    run_detail = RunService(db).get_run(run_id, user_id)
    total_cost = sum((r.estimated_cost_usd for r in usage_rows), Decimal("0"))
    total_tokens = sum(r.total_tokens for r in usage_rows)

    specialist_scores = {
        AgentType.BACKEND_LEAD.value: agent_average(be_cat),
        AgentType.FRONTEND_LEAD.value: agent_average(fe_cat),
        AgentType.QA_LEAD.value: agent_average(qa_cat),
    }
    specialist_ok = all(s >= 4.0 for s in specialist_scores.values())

    return {
        "scenario_id": scenario["id"],
        "title": scenario["title"],
        "run_id": str(run_id),
        "status": run_detail["status"],
        "validation_status": "passed"
        if schema_ok and artifacts_ok and specialist_ok
        else "failed",
        "runtime_ms": elapsed_ms,
        "total_tokens": total_tokens,
        "total_cost_usd": str(total_cost),
        "schema_validation_pct": 100.0 if schema_ok else 0.0,
        "artifacts_generated_pct": 100.0 if artifacts_ok else round(
            100.0 * len(required_package & found_types) / len(required_package), 1
        ),
        "schema_validation_ok": schema_ok,
        "artifacts_ok": artifacts_ok,
        "artifacts": sorted(a.artifact_type.value for a in arts),
        "missing_artifacts": sorted(s.value for s in required_package - found_types),
        "agent_usage": usage_by_agent,
        "backend_categories": be_cat,
        "frontend_categories": fe_cat,
        "qa_categories": qa_cat,
        "specialist_scores": specialist_scores,
        "specialist_scores_ok": specialist_ok,
        "cost_tracking_ok": len(usage_rows) >= 6 and total_tokens > 0,
        "missing_agents": missing_agents,
        "failed_agents": failed_agents,
        "execution_count": len(executions),
    }


def _checkpoint_ok(db, run_id: UUID) -> bool:
    config = {"configurable": {"thread_id": str(run_id)}}
    checkpointer = get_checkpointer()
    handlers = {
        "ingest": lambda s: {},
        "finalize_implementation": lambda s: {},
        "parallel_specialists": lambda s: {},
        "join_specialists": lambda s: {},
    }
    for at in IMPLEMENTATION_AGENTS:
        handlers[at.value] = lambda s: {}
    graph = build_phase2_implementation_graph(handlers).compile(checkpointer=checkpointer)
    state = graph.get_state(config)
    has_outputs = bool(
        state.values.get("planner_output")
        or state.values.get("backend_output")
        or state.values.get("qa_output")
    )
    return bool(state.values) and has_outputs


def _write_report(payload: dict) -> None:
    s = payload["summary"]
    civil = payload["scenarios"][0] if payload["scenarios"] else {}
    usage = civil.get("agent_usage") or {}
    lines = [
        "# Sprint 4B — Implementation Report",
        "",
        f"**Generated:** {payload['generated_at']}",
        f"**Graph:** `{payload['preflight'].get('graph_version', 'v2-phase2-implementation')}`",
        f"**Model:** {payload['preflight'].get('model')}",
        f"**Gate:** {'PASS' if payload['gate_passed'] else 'FAIL'}",
        "",
        "## Implementation summary",
        "",
        "Specialist agents (Backend, Frontend, QA Lead) use `LLMAgent`, prompt templates v1.1.0, "
        "Pydantic v2 schemas, `build_artifacts_for_agent` (six artifacts each), and run in parallel after "
        "Planner → Business Analyst → System Architect on graph `v2-phase2-implementation`. "
        "Discovery agents and prompts were not modified.",
        "",
        "## Validation results",
        "",
        f"| Check | Result |",
        f"|-------|--------|",
        f"| Schema validation | {s['schema_validation_pct']}% |",
        f"| Artifacts generated | {s['artifacts_generated_pct']}% |",
        f"| Backend Lead score | {s.get('backend_score', 'n/a')} |",
        f"| Frontend Lead score | {s.get('frontend_score', 'n/a')} |",
        f"| QA Lead score | {s.get('qa_score', 'n/a')} |",
        f"| Cost tracking | {'OK' if s['cost_tracking_ok'] else 'FAIL'} |",
        f"| Checkpoint recovery | {'PASS' if s['checkpoint_recovery_ok'] else 'FAIL'} |",
        "",
        "## Civil Estimation run",
        "",
        f"- **Run ID:** `{civil.get('run_id', 'n/a')}`",
        f"- **Status:** {civil.get('status', 'n/a')}",
        f"- **Runtime:** {civil.get('runtime_ms', 0)} ms",
        f"- **Tokens:** {civil.get('total_tokens', 0)}",
        f"- **Cost (USD):** {civil.get('total_cost_usd', '0')}",
        "",
        "### Per-agent cost",
        "",
        "| Agent | Tokens | Cost USD | ms |",
        "|-------|--------|----------|-----|",
    ]
    for agent, u in sorted(usage.items()):
        lines.append(
            f"| {agent} | {u.get('total_tokens', 0)} | {u.get('estimated_cost_usd', '0')} | {u.get('execution_time_ms', 0)} |"
        )
    lines.extend([
        "",
        "### Artifacts produced",
    ])
        "",
    ]
    for art in civil.get("artifacts") or []:
        lines.append(f"- `{art}`")
    if civil.get("missing_artifacts"):
        lines.extend(["", "### Missing artifacts", ""] + [f"- `{a}`" for a in civil["missing_artifacts"]])

    lines.extend([
        "",
        "## Specialist scores (Civil)",
        "",
        json.dumps(civil.get("specialist_scores") or {}, indent=2),
        "",
        "## Known gaps",
        "",
    ])
    gaps = list(payload.get("known_gaps") or [])
    if civil.get("failed_agents"):
        gaps.append(f"Failed agents: {civil['failed_agents']}")
    if gaps:
        for gap in gaps:
            lines.append(f"- {gap}")
    else:
        lines.append("- None recorded for this validation run.")
    lines.extend([
        "",
        "### Operational notes",
        "",
        "- Gate script forces `GRAPH_VERSION=v2-phase2-implementation` (overrides repo `.env` discovery default).",
        "- Requires `openai` Python package (`pip install openai` or editable install of `backend`).",
        "- PM and CTO agents are out of scope for Sprint 4B; package anchor is QA Lead.",
    ])
    lines.extend([
        "",
        "## Raw results",
        "",
        f"See `{JSON_PATH.relative_to(_REPO).as_posix()}` for full JSON.",
        "",
    ])
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    redis_mod.get_redis_client = lambda: _FakeRedis()
    get_checkpointer.cache_clear()

    preflight = _preflight()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    if not preflight["api_key_detected"]:
        payload = {
            "generated_at": datetime.now(UTC).isoformat(),
            "preflight": preflight,
            "gate_passed": False,
            "known_gaps": ["OPENAI_API_KEY not set — run blocked"],
            "scenarios": [],
            "summary": {},
        }
        JSON_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        _write_report(payload)
        print("OPENAI_API_KEY not set — blocked report written.")
        return 1

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()

    scenarios = [CIVIL_SCENARIO]
    if os.environ.get("IMPLEMENTATION_GATE_PILOTS", "").lower() in ("1", "true", "yes"):
        pilot_ids = {"food_delivery", "hospital_mgmt", "crm_saas"}
        scenarios.extend(s for s in DEMO_SCENARIOS if s["id"] in pilot_ids)

    prompt_versions = preflight["prompt_versions"]
    results = []
    print("=== Sprint 4B Implementation Gate ===")
    for i, scenario in enumerate(scenarios, 1):
        print(f"  [{i}/{len(scenarios)}] {scenario['id']}...", flush=True)
        results.append(_run_scenario(db, scenario, prompt_versions))

    checkpoint_ok = bool(results and _checkpoint_ok(db, UUID(results[0]["run_id"])))
    civil = results[0]
    gate_passed = (
        civil["schema_validation_ok"]
        and civil["artifacts_ok"]
        and civil["specialist_scores_ok"]
        and civil["cost_tracking_ok"]
        and checkpoint_ok
        and civil["status"] == RunStatus.COMPLETED.value
    )

    known_gaps: list[str] = []
    if not checkpoint_ok:
        known_gaps.append("Checkpoint recovery probe did not find expected state keys.")
    if not civil.get("cost_tracking_ok"):
        known_gaps.append("LLM usage rows missing or zero tokens for one or more agents.")
    if not civil.get("specialist_scores_ok"):
        known_gaps.append("One or more specialist scores below 4.0 threshold.")
    if not civil.get("artifacts_ok"):
        known_gaps.append(f"Package missing artifacts: {civil.get('missing_artifacts')}")

    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "preflight": preflight,
        "gate_passed": gate_passed,
        "known_gaps": known_gaps,
        "scenarios": results,
        "summary": {
            "schema_validation_pct": civil["schema_validation_pct"],
            "artifacts_generated_pct": civil["artifacts_generated_pct"],
            "backend_score": civil["specialist_scores"].get(AgentType.BACKEND_LEAD.value),
            "frontend_score": civil["specialist_scores"].get(AgentType.FRONTEND_LEAD.value),
            "qa_score": civil["specialist_scores"].get(AgentType.QA_LEAD.value),
            "cost_tracking_ok": civil["cost_tracking_ok"],
            "checkpoint_recovery_ok": checkpoint_ok,
            "total_cost_usd": str(sum(Decimal(r["total_cost_usd"]) for r in results)),
            "total_tokens": sum(r["total_tokens"] for r in results),
            "total_runtime_ms": sum(r["runtime_ms"] for r in results),
        },
    }
    JSON_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    _write_report(payload)

    print(f"Gate: {'PASS' if gate_passed else 'FAIL'}")
    print(f"Report: {REPORT_PATH}")
    return 0 if gate_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
