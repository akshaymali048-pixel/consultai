#!/usr/bin/env python3
"""
Sprint 3.7 — Schema debug: raw LLM JSON vs Pydantic validation for 3 pilot scenarios.
Writes docs/SCHEMA_DEBUG_REPORT.md and docs/reports/schema_debug_results.json
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path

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
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())


_load_repo_dotenv()

from pydantic import ValidationError

from app.agents.evaluation.demo_scenarios import DEMO_SCENARIOS
from app.agents.implementations.llm_agent import LLMAgent
from app.agents.interfaces.base_agent import AgentContext
from app.agents.schemas.business_analyst import BusinessAnalystOutput
from app.agents.schemas.planner import PlannerOutput
from app.agents.schemas.system_architect import SystemArchitectOutput
from app.config.settings import get_settings
from app.domain.enums import AgentType

PILOT_IDS = ("food_delivery", "hospital_mgmt", "crm_saas")
OUT_JSON = _REPO / "docs" / "reports" / "schema_debug_results.json"
OUT_MD = _REPO / "docs" / "SCHEMA_DEBUG_REPORT.md"


def _validate_agent(agent_type: AgentType, raw: str) -> dict:
    try:
        data = json.loads(raw)
        parsed_ok = True
        parse_error = None
    except json.JSONDecodeError as e:
        return {
            "parse_ok": False,
            "parse_error": str(e),
            "parsed_json": None,
            "validation_ok": False,
            "validation_errors": [str(e)],
            "top_level_keys": [],
        }

    schemas = {
        AgentType.PLANNER: PlannerOutput,
        AgentType.BUSINESS_ANALYST: BusinessAnalystOutput,
        AgentType.SYSTEM_ARCHITECT: SystemArchitectOutput,
    }
    model = schemas[agent_type]
    top_keys = list(data.keys()) if isinstance(data, dict) else []
    try:
        model.model_validate(data)
        return {
            "parse_ok": parsed_ok,
            "parse_error": None,
            "parsed_json": data,
            "validation_ok": True,
            "validation_errors": [],
            "top_level_keys": top_keys,
        }
    except ValidationError as e:
        return {
            "parse_ok": parsed_ok,
            "parse_error": None,
            "parsed_json": data,
            "validation_ok": False,
            "validation_errors": e.errors(),
            "top_level_keys": top_keys,
        }


def _run_agent(agent_type: AgentType, ctx: AgentContext) -> dict:
    from app.agents.prompts import PromptRenderer, get_prompt_loader
    from app.infrastructure.llm.client import LLMRequest
    from app.infrastructure.llm.factory import get_llm_client

    get_settings.cache_clear()
    settings = get_settings()
    loader = get_prompt_loader()
    template = loader.load(agent_type, config=ctx.config)
    rendered = PromptRenderer().render(template, ctx)
    request = LLMRequest(
        system_prompt=rendered.system_prompt,
        user_prompt=rendered.user_prompt,
        model=ctx.config.get("llm_model") or settings.openai_model,
        temperature=float(ctx.config.get("temperature", 0.2)),
        max_output_tokens=int(ctx.config.get("max_output_tokens", 4096)),
        response_format="json",
        metadata={"agent_type": agent_type.value, "template_id": rendered.template_id},
    )
    try:
        response = get_llm_client("openai").complete(request)
        raw = response.content
        val = _validate_agent(agent_type, raw)
        token_usage = {
            "provider": response.provider,
            "model_name": response.model_name,
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens,
        }
        agent = LLMAgent(agent_type)
        execute_ok = False
        execute_error = None
        try:
            agent.execute(ctx)
            execute_ok = True
        except Exception as exc:
            execute_error = f"{type(exc).__name__}: {str(exc)[:3000]}"
        return {
            "execute_ok": execute_ok,
            "execute_error": execute_error,
            "raw_llm_response": raw[:12000],
            "token_usage": token_usage,
            **val,
        }
    except Exception as exc:
        err_str = str(exc)
        return {
            "execute_ok": False,
            "execute_error": f"{type(exc).__name__}: {err_str[:3000]}",
            "raw_llm_response": None,
            "token_usage": None,
            "parse_ok": False,
            "parse_error": err_str,
            "parsed_json": None,
            "validation_ok": False,
            "validation_errors": [err_str],
            "top_level_keys": [],
        }


def main() -> int:
    if not os.environ.get("OPENAI_API_KEY"):
        print("OPENAI_API_KEY required")
        return 1

    get_settings.cache_clear()
    settings = get_settings()
    results: list[dict] = []

    for sid in PILOT_IDS:
        scenario = next(s for s in DEMO_SCENARIOS if s["id"] == sid)
        print(f"Scenario: {sid}...", flush=True)
        ctx_base = {
            "run_id": f"debug-{sid}",
            "project_id": "debug-project",
            "workspace_id": "debug-ws",
            "product_idea": scenario["product_idea"],
            "title": scenario["title"],
            "upstream_outputs": {},
            "config": {"llm_provider": "openai", "llm_model": settings.openai_model},
        }

        planner_ctx = AgentContext(**ctx_base)
        planner_res = _run_agent(AgentType.PLANNER, planner_ctx)
        planner_out = planner_res.get("parsed_json") or {}

        ba_ctx = AgentContext(**{**ctx_base, "upstream_outputs": {"planner": planner_out}})
        ba_res = _run_agent(AgentType.BUSINESS_ANALYST, ba_ctx)
        ba_out = ba_res.get("parsed_json") or {}

        arch_ctx = AgentContext(
            **{
                **ctx_base,
                "upstream_outputs": {"planner": planner_out, "business_analyst": ba_out},
            }
        )
        arch_res = _run_agent(AgentType.SYSTEM_ARCHITECT, arch_ctx)

        results.append(
            {
                "scenario_id": sid,
                "title": scenario["title"],
                "model": settings.openai_model,
                "planner": planner_res,
                "business_analyst": ba_res,
                "system_architect": arch_res,
            }
        )

    # Rates
    n = len(results) * 3
    ok = sum(
        1
        for r in results
        for k in ("planner", "business_analyst", "system_architect")
        if r[k].get("validation_ok")
    )
    rate = round(100.0 * ok / n, 1) if n else 0.0
    per_agent = {}
    for agent_key in ("planner", "business_analyst", "system_architect"):
        hits = sum(1 for r in results if r[agent_key].get("validation_ok"))
        per_agent[agent_key] = round(100.0 * hits / len(results), 1) if results else 0.0

    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "model": settings.openai_model,
        "prompt_version": "1.2.0",
        "validation_rate_pct": rate,
        "per_agent_validation_pct": per_agent,
        "scenarios": results,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    _write_markdown(payload)
    print(f"\nValidation rate: {rate}%")
    print(f"Planner: {per_agent['planner']}% BA: {per_agent['business_analyst']}% Architect: {per_agent['system_architect']}%")
    print(f"Wrote {OUT_MD}")
    return 0 if rate >= 95.0 and all(v >= 95.0 for v in per_agent.values()) else 1


def _write_markdown(payload: dict) -> None:
    lines = [
        "# Schema Debug Report (Sprint 3.7)",
        "",
        f"**Generated:** {payload['generated_at']}  ",
        f"**Model:** `{payload['model']}`  ",
        f"**Prompt version:** {payload['prompt_version']}  ",
        f"**Overall validation rate:** {payload['validation_rate_pct']}%  ",
        "",
        "## Per-agent validation rate",
        "",
        "| Agent | Pass rate (3 scenarios) | Target |",
        "|-------|-------------------------|--------|",
    ]
    for agent, pct in payload["per_agent_validation_pct"].items():
        lines.append(f"| {agent} | {pct}% | ≥ 95% |")

    for sc in payload["scenarios"]:
        lines += ["", f"## {sc['title']} (`{sc['scenario_id']}`)", ""]
        for agent_key, label in (
            ("planner", "Planner"),
            ("business_analyst", "Business Analyst"),
            ("system_architect", "System Architect"),
        ):
            a = sc[agent_key]
            lines += [
                f"### {label}",
                "",
                f"- **Execute OK:** {a.get('execute_ok')}  ",
                f"- **Parse OK:** {a.get('parse_ok')}  ",
                f"- **Validation OK:** {a.get('validation_ok')}  ",
                f"- **Top-level keys:** `{a.get('top_level_keys', [])}`  ",
            ]
            if a.get("token_usage"):
                lines.append(f"- **Tokens:** {a['token_usage'].get('total_tokens', 'n/a')}  ")
            if a.get("execute_error"):
                lines += ["", "**Execute error:**", "```", a["execute_error"][:2000], "```"]
            if a.get("validation_errors") and not a.get("validation_ok"):
                lines += ["", "**Validation errors:**", "```json", json.dumps(a["validation_errors"][:8], indent=2), "```"]
            if a.get("raw_llm_response"):
                preview = a["raw_llm_response"]
                if len(preview) > 2500:
                    preview = preview[:2500] + "\n... [truncated]"
                lines += ["", "**Raw LLM response (preview):**", "```json", preview, "```"]
            lines.append("")

    lines.append("---\n*Full JSON: docs/reports/schema_debug_results.json*\n")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
