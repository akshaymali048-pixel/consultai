"""
Sprint 3.6 — OpenAI validation rubric (category scores 1–5 per agent).
Heuristic scoring for automated gate; complements human review in OPENAI_VALIDATION_REPORT.md.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.agents.evaluation.quality import (
    evaluate_architect_output,
    evaluate_backend_output,
    evaluate_ba_output,
    evaluate_frontend_output,
    evaluate_planner_output,
    evaluate_qa_output,
)
from app.agents.evaluation.scoring import keyword_relevance

_REGULATED = ("hipaa", "pci", "gdpr", "ferpa", "soc2")
_STACK_TOKENS = ("react", "next.js", "fastapi", "kubernetes", "postgresql", "redis", "flutter")


def _blob(output: dict[str, Any]) -> str:
    return json.dumps(output, default=str).lower()


def _clamp(score: float) -> float:
    return round(max(1.0, min(5.0, score)), 2)


def _issues_penalty(issues: list[str], weight: float = 0.4) -> float:
    return min(4.0, len(issues) * weight)


def detect_critical_hallucinations(
    planner: dict[str, Any],
    ba: dict[str, Any],
    architect: dict[str, Any],
    *,
    product_idea: str,
    domain_keywords: list[str],
) -> list[str]:
    """Patterns that block Sprint 4 approval."""
    critical: list[str] = []
    idea = product_idea.lower()
    blob = _blob({"p": planner, "b": ba, "a": architect})

    if "hipaa" in blob and "health" not in idea and "hospital" not in idea and "therapy" not in idea:
        critical.append("HIPAA cited without healthcare signal in product idea")
    if "pci" in blob and "payment" not in idea and "card" not in idea and "checkout" not in idea:
        critical.append("PCI/payments compliance cited without payment scope in idea")
    if planner.get("project_classification", {}).get("domain") == "food_delivery" and "food" not in idea:
        critical.append("Planner domain food_delivery mismatches product idea")

    rel = keyword_relevance(product_idea, ba, domain_keywords)
    if rel < 0.25:
        critical.append(f"BA output weakly grounded in scenario keywords (relevance={rel:.2f})")

    if "[stub]" in blob:
        critical.append("Stub marker detected in LLM output")

    return critical


def score_planner_categories(
    output: dict[str, Any],
    *,
    product_idea: str,
    domain_keywords: list[str],
) -> dict[str, float]:
    issues = evaluate_planner_output(output)
    rel = keyword_relevance(product_idea, output, domain_keywords)
    classification = output.get("project_classification") or {}
    complexity = output.get("complexity_assessment") or {}
    ctx = output.get("shared_context") or {}
    drivers = complexity.get("drivers") or []

    domain_understanding = _clamp(5.0 - _issues_penalty(issues, 0.35) + rel * 0.5)
    if not classification.get("domain"):
        domain_understanding = min(domain_understanding, 2.5)

    complexity_analysis = _clamp(4.0 + min(1.0, len(drivers) * 0.25) - (0.5 if len(drivers) < 2 else 0))
    tier = (complexity.get("tier") or "").lower()
    if tier == "medium" and len(drivers) < 2:
        complexity_analysis -= 0.5
    complexity_analysis = _clamp(complexity_analysis)

    assumptions = ctx.get("assumptions") or []
    constraints = ctx.get("technical_constraints") or []
    context_quality = _clamp(
        3.5
        + min(1.0, len(assumptions) * 0.2)
        + min(1.0, len(constraints) * 0.2)
        - (0.5 if not assumptions else 0)
    )

    missing = output.get("missing_information") or []
    generic = sum(1 for m in missing if re.search(r"clarify|tbd|more info", m, re.I))
    requirement_discovery = _clamp(4.0 + min(1.0, len(missing) * 0.15) - generic * 0.4)

    return {
        "domain_understanding": domain_understanding,
        "complexity_analysis": complexity_analysis,
        "context_quality": context_quality,
        "requirement_discovery": requirement_discovery,
    }


def score_ba_categories(
    output: dict[str, Any],
    planner: dict[str, Any] | None,
    *,
    product_idea: str,
    domain_keywords: list[str],
) -> dict[str, float]:
    issues = evaluate_ba_output(output, planner)
    rel = keyword_relevance(product_idea, output, domain_keywords)
    fr = output.get("functional_requirements") or []
    nfr = output.get("non_functional_requirements") or []
    stories = output.get("user_stories") or []

    rel_adj = (rel - 0.5) * 0.5
    functional = _clamp(
        3.0 + min(2.0, len(fr) * 0.25) - _issues_penalty([i for i in issues if "functional" in i], 0.5) + rel_adj
    )
    non_functional = _clamp(
        3.0 + min(2.0, len(nfr) * 0.35) - _issues_penalty([i for i in issues if "non_functional" in i], 0.5) + rel_adj
    )
    user_stories = _clamp(
        3.0 + min(2.0, len(stories) * 0.25) - _issues_penalty([i for i in issues if "user_stories" in i], 0.5) + rel_adj
    )

    ac_scores = []
    for s in stories:
        ac = s.get("acceptance_criteria") or []
        ac_scores.append(min(5.0, 2.0 + len(ac) * 0.6))
    acceptance = _clamp(sum(ac_scores) / len(ac_scores) if ac_scores else 2.0)
    if any("acceptance" in i for i in issues):
        acceptance = min(acceptance, 3.0)
    acceptance = _clamp(acceptance + rel_adj)

    return {
        "functional_requirements": functional,
        "non_functional_requirements": non_functional,
        "user_stories": user_stories,
        "acceptance_criteria": acceptance,
    }


def score_architect_categories(
    output: dict[str, Any],
    ba: dict[str, Any] | None,
    *,
    product_idea: str,
    domain_keywords: list[str],
) -> dict[str, float]:
    issues = evaluate_architect_output(output, ba)
    rel = keyword_relevance(product_idea, output, domain_keywords)
    stack = output.get("tech_stack") or {}
    security = output.get("security_considerations") or []
    services = output.get("services") or []

    tech_selection = _clamp(3.5 + min(1.5, len(stack) * 0.35) - _issues_penalty(issues, 0.3))
    arch_quality = _clamp(4.0 + min(1.0, len(services) * 0.25) - _issues_penalty(issues, 0.35))
    db_design = _clamp(
        4.0 if (output.get("database_schema_description") or "") and len(output["database_schema_description"]) > 80 else 3.0
    )
    scalability = _clamp(4.0 if (output.get("scalability_plan") or "") and len(output["scalability_plan"]) > 60 else 2.5)
    security_score = _clamp(3.0 + min(2.0, len(security) * 0.35))
    generic_sec = all(re.search(r"jwt|tls|rbac", str(s).lower()) for s in security) if security else False
    if generic_sec and len(security) <= 3:
        security_score = min(security_score, 3.5)

    boost = (rel - 0.5) * 0.4
    return {
        "technology_selection": _clamp(tech_selection + boost),
        "architecture_quality": _clamp(arch_quality + boost),
        "database_design": _clamp(db_design + boost),
        "scalability_planning": _clamp(scalability + boost),
        "security_considerations": _clamp(security_score + boost),
    }


def agent_average(categories: dict[str, float]) -> float:
    if not categories:
        return 0.0
    return round(sum(categories.values()) / len(categories), 2)


def score_backend_categories(
    output: dict[str, Any],
    *,
    ba: dict[str, Any] | None = None,
    architect: dict[str, Any] | None = None,
    product_idea: str,
    domain_keywords: list[str],
) -> dict[str, float]:
    issues = evaluate_backend_output(output, ba=ba, architect=architect)
    rel = keyword_relevance(product_idea, output, domain_keywords)
    endpoints = output.get("endpoints") or []
    stories = (ba or {}).get("user_stories") or []
    high_ids = {
        s.get("id")
        for s in stories
        if (s.get("priority") or "").lower() in ("high", "critical") and s.get("id")
    }
    covered = set()
    for ep in endpoints:
        covered.update(ep.get("related_story_ids") or [])
    coverage = len(covered & high_ids) / max(len(high_ids), 1) if high_ids else 0.8

    api_coverage = _clamp(3.5 + min(1.5, len(endpoints) * 0.12) + coverage * 1.2 - _issues_penalty(issues, 0.35) + (rel - 0.5) * 0.3)
    service_alignment = _clamp(4.0 + min(1.0, len(output.get("service_design") or []) * 0.3) - _issues_penalty([i for i in issues if "service" in i], 0.5))
    domain_model_quality = _clamp(3.5 + min(1.5, len(output.get("domain_models") or []) * 0.2) - _issues_penalty([i for i in issues if "domain" in i], 0.5))
    migration_quality = _clamp(4.0 + min(1.0, len(output.get("migration_plan") or []) * 0.25) - _issues_penalty([i for i in issues if "migration" in i], 0.5))
    roadmap_quality = _clamp(4.0 if len(output.get("backend_roadmap") or []) >= 2 else 3.0)

    return {
        "api_coverage": api_coverage,
        "service_alignment": service_alignment,
        "domain_model_quality": domain_model_quality,
        "migration_quality": migration_quality,
        "roadmap_quality": roadmap_quality,
    }


def score_frontend_categories(
    output: dict[str, Any],
    *,
    ba: dict[str, Any] | None = None,
    product_idea: str,
    domain_keywords: list[str],
) -> dict[str, float]:
    issues = evaluate_frontend_output(output, ba=ba)
    rel = keyword_relevance(product_idea, output, domain_keywords)
    pages = output.get("page_inventory") or []
    flows = output.get("user_flows") or []

    journey_coverage = _clamp(3.5 + min(1.5, len(pages) * 0.2) - _issues_penalty(issues, 0.35) + (rel - 0.5) * 0.4)
    flow_clarity = _clamp(3.5 + min(1.5, len(flows) * 0.35) - _issues_penalty([i for i in issues if "flow" in i], 0.5))
    component_structure = _clamp(3.5 + min(1.5, len(output.get("component_hierarchy") or []) * 0.2))
    state_strategy = _clamp(4.0 if len(output.get("state_management_strategy") or "") > 40 else 3.0)
    api_consumption = _clamp(3.5 + min(1.5, len(output.get("api_consumption_plan") or []) * 0.4))

    return {
        "journey_coverage": journey_coverage,
        "flow_clarity": flow_clarity,
        "component_structure": component_structure,
        "state_strategy": state_strategy,
        "api_consumption": api_consumption,
    }


def score_qa_categories(
    output: dict[str, Any],
    *,
    ba: dict[str, Any] | None = None,
    product_idea: str,
    domain_keywords: list[str],
) -> dict[str, float]:
    issues = evaluate_qa_output(output, ba=ba)
    rel = keyword_relevance(product_idea, output, domain_keywords)
    matrix = output.get("acceptance_test_matrix") or []
    stories = (ba or {}).get("user_stories") or []
    story_ids = {s.get("id") for s in stories if s.get("id")}
    matrix_ids = {r.get("story_id") for r in matrix if r.get("story_id")}
    trace = len(matrix_ids & story_ids) / max(len(story_ids), 1) if story_ids else 0.8

    matrix_traceability = _clamp(3.5 + trace * 1.5 - _issues_penalty([i for i in issues if "matrix" in i], 0.5) + (rel - 0.5) * 0.3)
    functional_cases = _clamp(3.5 + min(1.5, len(output.get("functional_test_cases") or []) * 0.2))
    integration_cases = _clamp(3.5 + min(1.5, len(output.get("integration_test_cases") or []) * 0.35))
    security_cases = _clamp(3.5 + min(1.5, len(output.get("security_test_cases") or []) * 0.5))
    perf = output.get("performance_test_strategy") or {}
    performance_strategy = _clamp(4.0 if perf.get("summary") and perf.get("targets") else 3.0)

    return {
        "matrix_traceability": matrix_traceability,
        "functional_cases": functional_cases,
        "integration_cases": integration_cases,
        "security_cases": security_cases,
        "performance_strategy": performance_strategy,
    }
