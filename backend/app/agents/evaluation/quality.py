"""
CONSULTAI Agent Output Quality Checks
=====================================
Purpose: Programmatic completeness/consistency checks for discovery and specialist agents.
Why it exists: Gate quality before release; Sprint 4B implementation specialists.
Dependencies: agent output dicts from executions.
Future extension: LLM-as-judge scoring; embedding similarity to golden sets.
"""

import re
from typing import Any


def evaluate_planner_output(output: dict[str, Any]) -> list[str]:
    """Return list of quality issue strings (empty = pass)."""
    issues: list[str] = []
    required = (
        "project_classification",
        "complexity_assessment",
        "domain_analysis",
        "consultation_plan",
        "shared_context",
    )
    for key in required:
        if key not in output or not output[key]:
            issues.append(f"planner missing or empty: {key}")
    ctx = output.get("shared_context") or {}
    if not ctx.get("assumptions"):
        issues.append("planner shared_context.assumptions empty")
    if not ctx.get("technical_constraints"):
        issues.append("planner shared_context.technical_constraints empty")
    plan = output.get("consultation_plan") or {}
    if not plan.get("objectives") or not plan.get("deliverables"):
        issues.append("planner consultation_plan incomplete")
    return issues


def evaluate_ba_output(output: dict[str, Any], planner: dict[str, Any] | None = None) -> list[str]:
    issues: list[str] = []
    if not output.get("brd_summary"):
        issues.append("ba missing executive summary (brd_summary)")
    if len(output.get("functional_requirements") or []) < 3:
        issues.append("ba functional_requirements < 3")
    if len(output.get("non_functional_requirements") or []) < 2:
        issues.append("ba non_functional_requirements < 2")
    if len(output.get("user_stories") or []) < 3:
        issues.append("ba user_stories < 3")
    for story in output.get("user_stories") or []:
        if not story.get("acceptance_criteria"):
            issues.append(f"ba story {story.get('id')} missing acceptance_criteria")
            break
    if planner:
        domain = (planner.get("project_classification") or {}).get("domain", "").lower()
        summary = (output.get("brd_summary") or "").lower()
        # Skip domain-in-summary heuristic for stub CI output and short templated summaries
        if (
            domain
            and "[stub]" not in summary
            and domain.replace("_", " ") not in summary
            and len(summary) < 80
        ):
            issues.append("ba summary may not reflect planner domain")
    return issues


def evaluate_architect_output(
    output: dict[str, Any],
    ba: dict[str, Any] | None = None,
) -> list[str]:
    issues: list[str] = []
    if not output.get("architecture_overview"):
        issues.append("architect missing architecture_overview")
    if not output.get("tech_stack"):
        issues.append("architect missing tech_stack")
    if not output.get("database_schema_description"):
        issues.append("architect missing database_schema_description")
    if not output.get("scalability_plan"):
        issues.append("architect missing scalability_plan")
    if not output.get("security_considerations"):
        issues.append("architect missing security_considerations")
    if len(output.get("services") or []) < 1:
        issues.append("architect services empty")
    if ba:
        fr_count = len(ba.get("functional_requirements") or [])
        if fr_count > 5 and len(output.get("services") or []) < 2:
            issues.append("architect may be under-scoped vs BA requirements")
    return issues


_PATH_RE = re.compile(r"^/[a-z0-9_./{}-]+$", re.I)


def evaluate_backend_output(
    output: dict[str, Any],
    *,
    ba: dict[str, Any] | None = None,
    architect: dict[str, Any] | None = None,
) -> list[str]:
    issues: list[str] = []
    if not output.get("api_summary"):
        issues.append("backend missing api_summary")
    endpoints = output.get("endpoints") or []
    if len(endpoints) < 8:
        issues.append("backend endpoints < 8")
    for ep in endpoints:
        if not ep.get("method") or not ep.get("path"):
            issues.append("backend endpoint missing method or path")
            break
        if not _PATH_RE.match(str(ep.get("path", ""))):
            issues.append(f"backend invalid path: {ep.get('path')}")
            break
    if len(output.get("domain_models") or []) < 5:
        issues.append("backend domain_models < 5")
    migration = output.get("migration_plan") or []
    if len(migration) < 3:
        issues.append("backend migration_plan < 3")
    orders = [m.get("order") for m in migration if m.get("order") is not None]
    if orders and orders != sorted(orders):
        issues.append("backend migration_plan not ordered")
    if len(output.get("service_design") or []) < 1:
        issues.append("backend service_design empty")
    if architect:
        arch_names = {s.get("name", "").lower() for s in architect.get("services") or [] if s.get("name")}
        be_names = {s.get("name", "").lower() for s in output.get("service_design") or [] if s.get("name")}
        if arch_names and not (arch_names & be_names):
            issues.append("backend service_design may not align with architect services")
    if ba:
        story_ids = {s.get("id") for s in ba.get("user_stories") or [] if s.get("id")}
        high_critical = {
            s.get("id")
            for s in ba.get("user_stories") or []
            if (s.get("priority") or "").lower() in ("high", "critical") and s.get("id")
        }
        if high_critical:
            covered = set()
            for ep in endpoints:
                covered.update(ep.get("related_story_ids") or [])
            missing = high_critical - covered
            if missing:
                issues.append(f"backend missing endpoint coverage for stories: {sorted(missing)[:3]}")
        if story_ids and len(endpoints) < len(story_ids) // 2:
            issues.append("backend endpoint count low vs story count")
    return issues


def evaluate_frontend_output(
    output: dict[str, Any],
    *,
    ba: dict[str, Any] | None = None,
) -> list[str]:
    issues: list[str] = []
    pages = output.get("page_inventory") or []
    if len(pages) < 5:
        issues.append("frontend page_inventory < 5")
    routes = [p.get("route") for p in pages if p.get("route")]
    if len(routes) != len(set(routes)):
        issues.append("frontend duplicate routes")
    flows = output.get("user_flows") or []
    if len(flows) < 3:
        issues.append("frontend user_flows < 3")
    page_ids = {p.get("id") for p in pages if p.get("id")}
    for flow in flows:
        if len(flow.get("steps") or []) < 4:
            issues.append(f"frontend flow {flow.get('id')} has < 4 steps")
            break
        entry = flow.get("entry_screen_id")
        if entry and entry not in page_ids:
            issues.append(f"frontend flow entry_screen_id invalid: {entry}")
            break
    if len(output.get("component_hierarchy") or []) < 5:
        issues.append("frontend component_hierarchy < 5")
    blob = str(output)
    if re.search(r"/v1/[a-z]", blob, re.I):
        issues.append("frontend must not invent REST API paths in JSON")
    if ba:
        high_critical = {
            s.get("id")
            for s in ba.get("user_stories") or []
            if (s.get("priority") or "").lower() in ("high", "critical") and s.get("id")
        }
        if high_critical:
            covered = set()
            for p in pages:
                covered.update(p.get("related_story_ids") or [])
            if high_critical - covered:
                issues.append("frontend missing page coverage for high/critical stories")
    return issues


def evaluate_qa_output(
    output: dict[str, Any],
    *,
    ba: dict[str, Any] | None = None,
) -> list[str]:
    issues: list[str] = []
    if not output.get("test_strategy_summary"):
        issues.append("qa missing test_strategy_summary")
    matrix = output.get("acceptance_test_matrix") or []
    functional = output.get("functional_test_cases") or []
    integration = output.get("integration_test_cases") or []
    security = output.get("security_test_cases") or []
    if len(functional) < 5:
        issues.append("qa functional_test_cases < 5")
    if len(integration) < 3:
        issues.append("qa integration_test_cases < 3")
    perf = output.get("performance_test_strategy") or {}
    if not perf.get("summary"):
        issues.append("qa missing performance_test_strategy.summary")
    all_cases = functional + integration + security
    ids = [c.get("id") for c in all_cases if c.get("id")]
    if len(ids) != len(set(ids)):
        issues.append("qa duplicate test case ids")
    if ba:
        story_ids = {s.get("id") for s in ba.get("user_stories") or [] if s.get("id")}
        matrix_ids = {r.get("story_id") for r in matrix if r.get("story_id")}
        if story_ids and not story_ids.issubset(matrix_ids):
            issues.append("qa acceptance_test_matrix missing story ids")
        nfr_blob = " ".join(
            str(x) for x in (ba.get("non_functional_requirements") or [])
        ).lower()
        if re.search(r"soc2|hipaa|gdpr|pci", nfr_blob) and len(security) < 2:
            issues.append("qa security_test_cases < 2 for compliance NFRs")
    return issues
