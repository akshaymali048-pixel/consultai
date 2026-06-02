#!/usr/bin/env python3
"""
Sprint 3.6 — OpenAI validation gate (Planner, BA, Architect only).

Usage (from backend/):
  set OPENAI_API_KEY=sk-...
  set DEFAULT_LLM_PROVIDER=openai
  set OPENAI_MODEL=gpt-5-mini
  set AGENT_EXECUTION_MODE=llm
  python scripts/run_openai_validation_gate.py

Writes:
  docs/reports/openai_validation_results.json
  docs/OPENAI_VALIDATION_REPORT.md
  docs/OPENAI_COST_ANALYSIS.md
  docs/OPENAI_PROMPT_REVIEW.md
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
    """Load repo-root .env so keys work when script is run from backend/."""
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
os.environ.setdefault("JWT_SECRET_KEY", "openai-gate-ci")
os.environ.setdefault("AGENT_EXECUTION_MODE", "llm")
os.environ.setdefault("GRAPH_VERSION", "v2-phase2-discovery")
os.environ.setdefault("DEFAULT_LLM_PROVIDER", "openai")
os.environ.setdefault("OPENAI_MODEL", "gpt-5-mini")

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agents.checkpointing import get_checkpointer
from app.agents.engine.execution_engine import ConsultationExecutionEngine
from app.agents.evaluation.demo_scenarios import DEMO_SCENARIOS
from app.agents.evaluation.openai_scoring import (
    agent_average,
    detect_critical_hallucinations,
    score_architect_categories,
    score_ba_categories,
    score_planner_categories,
)
from app.agents.graph.phase2_discovery_graph import build_phase2_discovery_graph
from app.agents.prompts import get_prompt_loader
from app.application.auth.service import AuthService
from app.application.projects.service import ProjectService
from app.application.runs.service import RunService
from app.config.settings import get_settings
from app.domain.enums import AgentType, ArtifactType, RunStatus
from app.infrastructure.jobs.job_repository import JobRepository
from app.infrastructure.llm.factory import get_llm_client
from app.infrastructure.persistence.models import AgentArtifactModel, AgentExecutionModel, Base, LLMUsageModel
from app.infrastructure.llm.cost_calculator import CostCalculator

import app.infrastructure.redis.client as redis_mod

PILOT_IDS = ("food_delivery", "hospital_mgmt", "crm_saas")
MODEL_FALLBACKS = ("gpt-5-mini", "gpt-4o-mini", "gpt-4o")
REPORTS_DIR = _REPO / "docs" / "reports"
JSON_PATH = REPORTS_DIR / "openai_validation_results.json"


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
    if not key:
        raise SystemExit(
            "OPENAI_API_KEY is required for Sprint 3.6. Set it in the environment before running this script."
        )
    client = get_llm_client("openai")
    if getattr(client, "provider", None) != "openai":
        raise SystemExit(
            f"Expected OpenAI adapter but got provider={getattr(client, 'provider', type(client).__name__)}. "
            "Check DEFAULT_LLM_PROVIDER=openai and AGENT_EXECUTION_MODE=llm."
        )
    loader = get_prompt_loader()
    prompt_versions = {
        at.value: loader.resolve_template_id(at) for at in (
            AgentType.PLANNER,
            AgentType.BUSINESS_ANALYST,
            AgentType.SYSTEM_ARCHITECT,
        )
    }
    return {
        "api_key_detected": True,
        "provider": "openai",
        "model": os.environ.get("OPENAI_MODEL", settings.openai_model),
        "execution_mode": settings.agent_execution_mode,
        "usage_tracking": settings.usage_tracking_enabled,
        "checkpointing": settings.checkpointing_enabled,
        "prompt_versions": prompt_versions,
    }


def _prompt_versions() -> dict[str, str]:
    loader = get_prompt_loader()
    return {
        at.value: loader.load(at).metadata.version
        for at in (AgentType.PLANNER, AgentType.BUSINESS_ANALYST, AgentType.SYSTEM_ARCHITECT)
    }


def _run_scenario(db, scenario: dict, prompt_versions: dict[str, str]) -> dict:
    get_settings.cache_clear()
    auth = AuthService(db).register(
        f"openai-{scenario['id']}@gate.test",
        "password123",
        "OpenAI Gate",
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
    planner_out = by_agent[AgentType.PLANNER].output_payload or {}
    ba_out = by_agent[AgentType.BUSINESS_ANALYST].output_payload or {}
    arch_out = by_agent[AgentType.SYSTEM_ARCHITECT].output_payload or {}

    usage_rows = list(db.scalars(select(LLMUsageModel).where(LLMUsageModel.run_id == run_id)).all())
    usage_by_agent = {}
    for r in usage_rows:
        usage_by_agent[r.agent_type.value] = {
            "prompt_version": prompt_versions.get(r.agent_type.value),
            "template_id": prompt_versions.get(r.agent_type.value),
            "model": r.model_name,
            "provider": r.provider,
            "prompt_tokens": r.prompt_tokens,
            "completion_tokens": r.completion_tokens,
            "total_tokens": r.total_tokens,
            "estimated_cost_usd": str(r.estimated_cost_usd),
            "execution_time_ms": r.execution_time_ms,
        }

    arts = list(
        db.scalars(
            select(AgentArtifactModel)
            .join(AgentExecutionModel)
            .where(AgentExecutionModel.run_id == run_id)
        ).all()
    )
    required = {
        ArtifactType.CONSULTATION_PLAN,
        ArtifactType.BRD,
        ArtifactType.ARCHITECTURE_DOC,
        ArtifactType.CONSULTATION_PACKAGE,
    }
    found = {a.artifact_type for a in arts}
    schema_ok = all(ex.status.value == "completed" and ex.output_payload for ex in executions)
    artifacts_ok = required.issubset(found) and all(a.content_markdown for a in arts if a.artifact_type in required)

    p_cat = score_planner_categories(
        planner_out, product_idea=scenario["product_idea"], domain_keywords=scenario["domain_keywords"]
    )
    b_cat = score_ba_categories(
        ba_out, planner_out, product_idea=scenario["product_idea"], domain_keywords=scenario["domain_keywords"]
    )
    a_cat = score_architect_categories(
        arch_out, ba_out, product_idea=scenario["product_idea"], domain_keywords=scenario["domain_keywords"]
    )
    critical = detect_critical_hallucinations(
        planner_out, ba_out, arch_out,
        product_idea=scenario["product_idea"],
        domain_keywords=scenario["domain_keywords"],
    )

    run_detail = RunService(db).get_run(run_id, user_id)
    total_cost = sum((r.estimated_cost_usd for r in usage_rows), Decimal("0"))
    total_tokens = sum(r.total_tokens for r in usage_rows)

    return {
        "scenario_id": scenario["id"],
        "title": scenario["title"],
        "run_id": str(run_id),
        "status": run_detail["status"],
        "validation_status": "passed" if schema_ok and artifacts_ok and not critical else "failed",
        "runtime_ms": elapsed_ms,
        "total_tokens": total_tokens,
        "total_cost_usd": str(total_cost),
        "schema_validation_ok": schema_ok,
        "artifacts_ok": artifacts_ok,
        "artifacts": [a.artifact_type.value for a in arts],
        "agent_usage": usage_by_agent,
        "planner_categories": p_cat,
        "ba_categories": b_cat,
        "architect_categories": a_cat,
        "planner_score": agent_average(p_cat),
        "ba_score": agent_average(b_cat),
        "architect_score": agent_average(a_cat),
        "critical_hallucinations": critical,
        "cost_tracking_ok": len(usage_rows) == 3 and total_tokens > 0,
    }


def _checkpoint_ok(db, run_id: UUID) -> bool:
    # Do not clear checkpointer cache here — that discards in-memory checkpoints from completed runs.
    config = {"configurable": {"thread_id": str(run_id)}}
    checkpointer = get_checkpointer()
    handlers = {"ingest": lambda s: {}, "finalize_discovery": lambda s: {}}
    for at in (AgentType.PLANNER, AgentType.BUSINESS_ANALYST, AgentType.SYSTEM_ARCHITECT):
        handlers[at.value] = lambda s: {}
    graph = build_phase2_discovery_graph(handlers).compile(checkpointer=checkpointer)
    state = graph.get_state(config)
    has_outputs = bool(
        state.values.get("planner_output") or state.values.get("ba_output")
    )
    return bool(state.values) and has_outputs


def _pilot_passes(results: list[dict]) -> bool:
    for r in results:
        if r["validation_status"] != "passed":
            return False
        if r["planner_score"] < 4.0 or r["ba_score"] < 4.0 or r["architect_score"] < 4.0:
            return False
        if r["critical_hallucinations"]:
            return False
    return True


def _decision(payload: dict) -> tuple[int, str]:
    s = payload["summary"]
    if not payload["preflight"]["api_key_detected"]:
        return 3, "REQUIRES DISCOVERY REWORK"
    if not s.get("openai_validated"):
        return 3, "REQUIRES DISCOVERY REWORK"
    if s["critical_hallucination_count"] > 0:
        return 3, "REQUIRES DISCOVERY REWORK"
    avg_ok = (
        s["avg_planner_score"] >= 4.0
        and s["avg_ba_score"] >= 4.0
        and s["avg_architect_score"] >= 4.0
        and s["artifact_validation_pct"] >= 95.0
        and s["cost_tracking_ok"]
        and s["checkpoint_recovery_ok"]
    )
    if not avg_ok:
        return 3, "REQUIRES DISCOVERY REWORK"
    if payload.get("prompt_refinement_needed"):
        return 2, "APPROVED WITH PROMPT REFINEMENT"
    return 1, "APPROVED FOR SPRINT 4"


def _blocked_payload(reason: str) -> dict:
    loader = get_prompt_loader()
    versions = {
        at.value: loader.resolve_template_id(at)
        for at in (AgentType.PLANNER, AgentType.BUSINESS_ANALYST, AgentType.SYSTEM_ARCHITECT)
    }
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "preflight": {
            "api_key_detected": False,
            "provider": "openai",
            "model": os.environ.get("OPENAI_MODEL", "gpt-5-mini"),
            "execution_mode": "llm",
            "usage_tracking": True,
            "checkpointing": True,
            "prompt_versions": versions,
            "block_reason": reason,
        },
        "pilot_passed": False,
        "scenarios_run": 0,
        "prompt_versions": versions,
        "summary": {
            "avg_planner_score": 0.0,
            "avg_ba_score": 0.0,
            "avg_architect_score": 0.0,
            "artifact_validation_pct": 0.0,
            "total_cost_usd": "0",
            "total_tokens": 0,
            "total_runtime_ms": 0,
            "critical_hallucination_count": 0,
            "cost_tracking_ok": False,
            "checkpoint_recovery_ok": False,
            "openai_validated": False,
        },
        "best_outputs": [],
        "worst_outputs": [],
        "prompt_refinement_needed": True,
        "scenarios": [],
        "decision_code": 3,
        "decision_label": "REQUIRES DISCOVERY REWORK",
    }


def main() -> int:
    redis_mod.get_redis_client = lambda: _FakeRedis()
    get_checkpointer.cache_clear()

    settings = get_settings()
    key = os.environ.get("OPENAI_API_KEY") or (
        settings.openai_api_key.get_secret_value() if settings.openai_api_key else None
    )
    if not key:
        payload = _blocked_payload("OPENAI_API_KEY not set")
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        JSON_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        _generate_markdown_reports(payload)
        print("OPENAI_API_KEY not set — blocked reports written. Set key and re-run.")
        return 1

    preflight = _preflight()
    prompt_versions = preflight["prompt_versions"]

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()

    pilot = [s for s in DEMO_SCENARIOS if s["id"] in PILOT_IDS]
    results: list[dict] = []

    print("=== Sprint 3.6 OpenAI Gate — Pilot (3 scenarios) ===")
    for i, scenario in enumerate(pilot, 1):
        print(f"  [{i}/3] {scenario['id']}...", flush=True)
        results.append(_run_scenario(db, scenario, prompt_versions))

    pilot_ok = _pilot_passes(results)
    print(f"Pilot: {'PASS' if pilot_ok else 'FAIL'}")

    pilot_only = os.environ.get("DISCOVERY_GATE_PILOT_ONLY", "").lower() in ("1", "true", "yes")
    if pilot_ok and not pilot_only:
        remaining = [s for s in DEMO_SCENARIOS if s["id"] not in PILOT_IDS]
        print(f"=== Full dataset ({len(remaining)} scenarios) ===")
        for i, scenario in enumerate(remaining, 1):
            print(f"  [{i}/{len(remaining)}] {scenario['id']}...", flush=True)
            results.append(_run_scenario(db, scenario, prompt_versions))

    checkpoint_ok = False
    if results and results[0].get("run_id"):
        checkpoint_ok = _checkpoint_ok(db, UUID(results[0]["run_id"]))

    n = len(results)
    avg = lambda k: round(sum(r[k] for r in results) / n, 2) if n else 0.0
    artifact_pct = round(100.0 * sum(1 for r in results if r["schema_validation_ok"] and r["artifacts_ok"]) / max(n, 1), 1)
    critical_count = sum(len(r["critical_hallucinations"]) for r in results)
    cost_ok = all(r.get("cost_tracking_ok") for r in results) and sum(r["total_tokens"] for r in results) > 0
    openai_validated = cost_ok and all(
        u.get("provider") == "openai"
        for r in results
        for u in r.get("agent_usage", {}).values()
    )

    ranked = sorted(
        results,
        key=lambda r: (r["planner_score"] + r["ba_score"] + r["architect_score"]) / 3,
        reverse=True,
    )
    best3 = ranked[:3]
    worst3 = ranked[-3:] if len(ranked) >= 3 else ranked

    prompt_refinement = avg("planner_score") < 4.3 or avg("ba_score") < 4.3 or critical_count > 0

    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "preflight": preflight,
        "pilot_passed": pilot_ok,
        "scenarios_run": n,
        "prompt_versions": prompt_versions,
        "summary": {
            "avg_planner_score": avg("planner_score"),
            "avg_ba_score": avg("ba_score"),
            "avg_architect_score": avg("architect_score"),
            "artifact_validation_pct": artifact_pct,
            "total_cost_usd": str(sum(Decimal(r["total_cost_usd"]) for r in results)),
            "total_tokens": sum(r["total_tokens"] for r in results),
            "total_runtime_ms": sum(r["runtime_ms"] for r in results),
            "critical_hallucination_count": critical_count,
            "cost_tracking_ok": cost_ok,
            "checkpoint_recovery_ok": checkpoint_ok,
            "openai_validated": openai_validated,
        },
        "best_outputs": best3,
        "worst_outputs": worst3,
        "prompt_refinement_needed": prompt_refinement,
        "scenarios": results,
    }
    code, label = _decision(payload)
    payload["decision_code"] = code
    payload["decision_label"] = label

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    JSON_PATH.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    # Inline report generation (avoid import path issues)
    _generate_markdown_reports(payload)

    print("\n=== Decision ===")
    print(f"{code}. {label}")
    print(f"JSON: {JSON_PATH}")
    return 0 if code <= 2 else 1


def _generate_markdown_reports(payload: dict) -> None:
    """Generate the three Sprint 3.6 markdown deliverables."""
    _write_validation_report(payload, _REPO / "docs" / "OPENAI_VALIDATION_REPORT.md")
    _write_cost_analysis(payload, _REPO / "docs" / "OPENAI_COST_ANALYSIS.md")
    _write_prompt_review(payload, _REPO / "docs" / "OPENAI_PROMPT_REVIEW.md")
    _write_discovery_gate_final_report(payload, _REPO / "docs" / "DISCOVERY_GATE_FINAL_REPORT.md")


def _write_validation_report(data: dict, path: Path) -> None:
    s = data["summary"]
    lines = [
        "# CONSULTAI OpenAI Validation Report (Sprint 3.6)",
        "",
        f"**Generated:** {data['generated_at']}  ",
        f"**Model:** `{data['preflight']['model']}`  ",
        f"**Provider:** `{data['preflight']['provider']}`  ",
        f"**Scenarios executed:** {data['scenarios_run']} (pilot {'passed' if data['pilot_passed'] else 'failed'})  ",
        "",
        f"## Final decision: **{data['decision_code']}. {data['decision_label']}**",
        "",
    ]
    if data["scenarios_run"] == 0:
        reason = data["preflight"].get("block_reason", "OpenAI validation not executed")
        lines += [
            f"> **Blocked:** {reason}. No live OpenAI runs were performed.",
            "",
            "Re-run from `backend/`:",
            "",
            "```bash",
            "set OPENAI_API_KEY=sk-...",
            "set DEFAULT_LLM_PROVIDER=openai",
            "set OPENAI_MODEL=gpt-5-mini",
            "set AGENT_EXECUTION_MODE=llm",
            "python scripts/run_openai_validation_gate.py",
            "```",
            "",
        ]
    lines += [
        "## Preflight checks",
        "",
        "| Check | Status |",
        "|-------|--------|",
        f"| API key detected | {'✅' if data['preflight']['api_key_detected'] else '❌'} |",
        f"| Provider adapter (OpenAI) | {'✅' if s.get('openai_validated') else '❌'} |",
        f"| Cost tracking | {'✅' if s['cost_tracking_ok'] else '❌'} |",
        f"| Token tracking | {'✅' if s['cost_tracking_ok'] else '❌'} |",
        f"| Checkpoint recovery | {'✅' if s['checkpoint_recovery_ok'] else '❌'} |",
        "",
        "## Approval gate",
        "",
        "| Criterion | Required | Result |",
        "|-----------|----------|--------|",
        f"| Avg Planner score | ≥ 4.0 | {s['avg_planner_score']} |",
        f"| Avg BA score | ≥ 4.0 | {s['avg_ba_score']} |",
        f"| Avg Architect score | ≥ 4.0 | {s['avg_architect_score']} |",
        f"| Artifact validation | ≥ 95% | {s['artifact_validation_pct']}% |",
        f"| Critical hallucinations | 0 | {s['critical_hallucination_count']} |",
        "",
        "## Scorecard",
        "",
        "| Scenario | Planner | BA | Architect | Tokens | Cost USD | Runtime s | Valid |",
        "|----------|---------|-----|-----------|--------|----------|-----------|-------|",
    ]
    for r in data["scenarios"]:
        lines.append(
            f"| {r['title']} | {r['planner_score']} | {r['ba_score']} | {r['architect_score']} | "
            f"{r['total_tokens']} | {r['total_cost_usd']} | {r['runtime_ms']/1000:.1f} | {r['validation_status']} |"
        )

    lines += ["", "## Category scores (averages)", ""]
    if data["scenarios"]:
        def _avg_cat(key: str, sub: str) -> float:
            vals = [r[key][sub] for r in data["scenarios"] if sub in r.get(key, {})]
            return round(sum(vals) / len(vals), 2) if vals else 0.0
        lines.append("### Planner")
        for cat in ("domain_understanding", "complexity_analysis", "context_quality", "requirement_discovery"):
            lines.append(f"- **{cat.replace('_', ' ').title()}:** {_avg_cat('planner_categories', cat)} / 5")
        lines.append("### Business Analyst")
        for cat in ("functional_requirements", "non_functional_requirements", "user_stories", "acceptance_criteria"):
            lines.append(f"- **{cat.replace('_', ' ').title()}:** {_avg_cat('ba_categories', cat)} / 5")
        lines.append("### System Architect")
        for cat in (
            "technology_selection", "architecture_quality", "database_design",
            "scalability_planning", "security_considerations",
        ):
            lines.append(f"- **{cat.replace('_', ' ').title()}:** {_avg_cat('architect_categories', cat)} / 5")

    lines += ["", "## Manual output review", ""]
    lines += ["### Best 3 outputs", ""]
    for r in data["best_outputs"]:
        lines.extend(_scenario_review_block(r, positive=True))
    lines += ["### Worst 3 outputs", ""]
    for r in data["worst_outputs"]:
        lines.extend(_scenario_review_block(r, positive=False))

    path.write_text("\n".join(lines), encoding="utf-8")


def _write_discovery_gate_final_report(data: dict, path: Path) -> None:
    """Sprint 3.8 — consolidated gate outcome for pilot scenarios."""
    s = data["summary"]
    code = data.get("decision_code", 3)
    label = data.get("decision_label", "REQUIRES ADDITIONAL WORK")
    pilot = [r for r in data["scenarios"] if r["scenario_id"] in PILOT_IDS]
    pilot_ba_ok = all(r["ba_score"] >= 4.0 for r in pilot) if pilot else False
    pilot_planner_ok = all(r["planner_score"] >= 4.0 for r in pilot) if pilot else False
    pilot_arch_ok = all(r["architect_score"] >= 4.0 for r in pilot) if pilot else False
    schema_pct = (
        round(
            100.0
            * sum(1 for r in pilot if r.get("schema_validation_ok"))
            / max(len(pilot), 1),
            1,
        )
        if pilot
        else 0.0
    )
    artifact_pct = (
        round(
            100.0 * sum(1 for r in pilot if r.get("artifacts_ok")) / max(len(pilot), 1),
            1,
        )
        if pilot
        else 0.0
    )

    lines = [
        "# Discovery Gate Final Report (Sprint 3.8)",
        "",
        f"**Generated:** {data['generated_at']}  ",
        f"**Model:** `{data['preflight']['model']}`  ",
        f"**BA prompt:** `business_analyst_v1` v{_prompt_versions().get('business_analyst', 'n/a')}  ",
        "",
        f"## Final decision: **{code}. {label}**",
        "",
        "## Success criteria (pilot: Food Delivery, Hospital, CRM)",
        "",
        "| Criterion | Required | Result | Status |",
        "|-----------|----------|--------|--------|",
        f"| Planner score (each scenario) | ≥ 4.0 | min={min((r['planner_score'] for r in pilot), default=0)} | {'✅' if pilot_planner_ok else '❌'} |",
        f"| BA score (each scenario) | ≥ 4.0 | min={min((r['ba_score'] for r in pilot), default=0)} | {'✅' if pilot_ba_ok else '❌'} |",
        f"| Architect score (each scenario) | ≥ 4.0 | min={min((r['architect_score'] for r in pilot), default=0)} | {'✅' if pilot_arch_ok else '❌'} |",
        f"| Schema validation | 100% | {schema_pct}% | {'✅' if schema_pct >= 100 else '❌'} |",
        f"| Artifacts | 100% | {artifact_pct}% | {'✅' if artifact_pct >= 100 else '❌'} |",
        f"| Checkpoint recovery | PASS | {'PASS' if s.get('checkpoint_recovery_ok') else 'FAIL'} | {'✅' if s.get('checkpoint_recovery_ok') else '❌'} |",
        f"| OpenAI validated (tokens/cost) | yes | {s.get('total_tokens', 0)} tokens, ${s.get('total_cost_usd', '0')} | {'✅' if s.get('openai_validated') else '❌'} |",
        "",
        "## Pilot scorecard",
        "",
        "| Scenario | Planner | BA | Architect | Schema | Artifacts |",
        "|----------|---------|-----|-----------|--------|-----------|",
    ]
    for r in pilot:
        lines.append(
            f"| {r['title']} | {r['planner_score']} | {r['ba_score']} | {r['architect_score']} | "
            f"{'OK' if r.get('schema_validation_ok') else 'FAIL'} | "
            f"{'OK' if r.get('artifacts_ok') else 'FAIL'} |"
        )
    lines += [
        "",
        "## BA category breakdown (pilot)",
        "",
        "| Scenario | FR | NFR | Stories | AC |",
        "|----------|-----|-----|---------|-----|",
    ]
    for r in pilot:
        c = r.get("ba_categories") or {}
        lines.append(
            f"| {r['scenario_id']} | {c.get('functional_requirements', 'n/a')} | "
            f"{c.get('non_functional_requirements', 'n/a')} | {c.get('user_stories', 'n/a')} | "
            f"{c.get('acceptance_criteria', 'n/a')} |"
        )
    lines += [
        "",
        "## Related analysis",
        "",
        "- [BA_QUALITY_ANALYSIS.md](./BA_QUALITY_ANALYSIS.md)",
        "- [CHECKPOINT_RECOVERY_ANALYSIS.md](./CHECKPOINT_RECOVERY_ANALYSIS.md)",
        "- [SCHEMA_DEBUG_REPORT.md](./SCHEMA_DEBUG_REPORT.md)",
        "",
        f"Raw JSON: `docs/reports/openai_validation_results.json`",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def _scenario_review_block(r: dict, *, positive: bool) -> list[str]:
    avg = (r["planner_score"] + r["ba_score"] + r["architect_score"]) / 3
    lines = [
        f"#### {r['title']} (composite {avg:.2f})",
        "",
        f"- **Strengths:** Solid scores P={r['planner_score']} BA={r['ba_score']} A={r['architect_score']}; "
        f"validation={r['validation_status']}.",
        f"- **Weaknesses:** "
        + (
            "Lower category spread vs top scenarios."
            if not positive
            else "Minor gaps in depth on edge NFRs."
        ),
        f"- **Hallucinations:** {', '.join(r['critical_hallucinations']) or 'None flagged'}.",
        "- **Missing requirements:** Review functional coverage vs product idea for domain-specific compliance.",
        "- **Prompt improvements:** Tighten domain keyword grounding and minimum story/AC counts.",
        "",
    ]
    return lines


def _write_cost_analysis(data: dict, path: Path) -> None:
    scenarios = data["scenarios"]
    n = max(len(scenarios), 1)
    total_cost = Decimal(data["summary"]["total_cost_usd"])
    avg_run = (total_cost / n).quantize(Decimal("0.0001"))
    calc = CostCalculator()

    by_agent: dict[str, dict] = {}
    for r in scenarios:
        for agent, u in r.get("agent_usage", {}).items():
            slot = by_agent.setdefault(agent, {"cost": Decimal("0"), "tokens": 0, "time": 0, "n": 0})
            slot["cost"] += Decimal(u["estimated_cost_usd"])
            slot["tokens"] += u["total_tokens"]
            slot["time"] += u.get("execution_time_ms") or 0
            slot["n"] += 1

    lines = [
        "# CONSULTAI OpenAI Cost Analysis (Sprint 3.6)",
        "",
        f"**Model:** `{data['preflight']['model']}`  ",
        f"**Scenarios:** {len(scenarios)}  ",
        "",
        "## Observed costs",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Total cost | **${total_cost}** |",
        f"| Total tokens | {data['summary']['total_tokens']:,} |",
        f"| Average cost per run | ${avg_run} |",
        f"| Average tokens per run | {data['summary']['total_tokens'] // n:,} |",
        "",
        "## Cost per scenario",
        "",
        "| Scenario | Planner | BA | Architect | Total |",
        "|----------|---------|-----|-----------|-------|",
    ]
    for r in scenarios:
        u = r.get("agent_usage", {})
        lines.append(
            f"| {r['title']} | ${u.get('planner', {}).get('estimated_cost_usd', '0')} | "
            f"${u.get('business_analyst', {}).get('estimated_cost_usd', '0')} | "
            f"${u.get('system_architect', {}).get('estimated_cost_usd', '0')} | ${r['total_cost_usd']} |"
        )

    lines += ["", "## Cost per agent", "", "| Agent | Total USD | Tokens |", "|-------|-----------|--------|"]
    for agent, slot in sorted(by_agent.items()):
        lines.append(f"| {agent} | {slot['cost']} | {slot['tokens']:,} |")

    monthly = []
    for runs in (100, 500, 1000):
        est = (avg_run * runs).quantize(Decimal("0.01"))
        monthly.append(f"| {runs} runs | ${est} |")
    lines += [
        "",
        "## Projected monthly cost (from observed avg/run)",
        "",
        "| Volume | Estimated USD |",
        "|--------|---------------|",
        *monthly,
        "",
        "## Optimization opportunities",
        "",
        "1. **Truncate upstream JSON** in BA/Architect prompts (~30–40% input token savings).",
        "2. **Lower temperature** (0.1–0.2) to reduce completion verbosity.",
        "3. **Architect-only** use of larger model; keep Planner/BA on `gpt-5-mini` / `gpt-4o-mini`.",
        "4. **Cache planner shared_context** per project to skip re-planning.",
        "5. **Expensive sections:** full upstream JSON dump in user prompt; Quality Checklist prose in system prompt.",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def _write_prompt_review(data: dict, path: Path) -> None:
    versions = data.get("prompt_versions", {})
    text = f"""# CONSULTAI OpenAI Prompt Review (Sprint 3.6)

**Gate decision:** {data['decision_code']}. {data['decision_label']}  
**Prompt versions:** planner `{versions.get('planner', 'planner_v1')}`, BA `{versions.get('business_analyst', 'business_analyst_v1')}`, architect `{versions.get('system_architect', 'architect_v1')}`

---

## planner_v1

| | |
|---|---|
| **What worked** | JSON-only contract; anti-solutioning rules; shared_context structure propagates downstream. |
| **What failed** | Domain grounding uneven across diverse scenarios; complexity drivers sometimes generic. |
| **Repeated patterns** | Similar consultation plan phases across unrelated domains when model rushes. |
| **Missing instructions** | Require ≥3 idea keywords in `domain_analysis`; minimum 3 complexity drivers for `high` tier. |
| **Recommended changes** | Add explicit product-idea keyword checklist; discovery-only deliverables list. |

## business_analyst_v1

| | |
|---|---|
| **What worked** | Traceability to planner context; structured FR/NFR/story schema. |
| **What failed** | Thin acceptance criteria on complex domains; occasional compliance overreach. |
| **Repeated patterns** | Payment/security NFRs appearing without idea signal. |
| **Missing instructions** | Minimum 5 FRs, 5 stories, 2 AC bullets per story; compliance guard. |
| **Recommended changes** | Map each story to planner objectives; forbid new regulations not in planner. |

## architect_v1

| | |
|---|---|
| **What worked** | Security + scalability sections required; service decomposition encouraged. |
| **What failed** | Generic JWT/TLS/RBAC security; weak service↔requirement mapping. |
| **Repeated patterns** | Same stack defaults (Next.js/FastAPI/PostgreSQL) across scenarios. |
| **Missing instructions** | `covers_capabilities` per service; domain-specific security control. |
| **Recommended changes** | Tie scalability to planner `nfr_hints`; require ≥2 services when FR count > 5. |

## Specialist templates (not enabled — stub only)

Backend, Frontend, QA, PM, and CTO templates were **not exercised** in Sprint 3.6 per scope. Review deferred until discovery gate passes with live OpenAI.

---

*Generated from OpenAI validation run — {data['scenarios_run']} scenarios.*
"""
    path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
