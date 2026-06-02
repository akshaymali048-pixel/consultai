"""
Sprint 3.5 automated quality scoring (1–5) for discovery agents.
Proxies human rubric from AGENT_EVALUATION_FRAMEWORK.md using completeness + relevance + richness.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.agents.evaluation.quality import (
    evaluate_architect_output,
    evaluate_ba_output,
    evaluate_planner_output,
)

_STUB_MARKERS = ("[stub]", "food_delivery", "campus_students", "order-service")


def _output_blob(output: dict[str, Any]) -> str:
    return json.dumps(output, default=str).lower()


def keyword_relevance(product_idea: str, output: dict[str, Any], keywords: list[str]) -> float:
    """0.0–1.0 overlap between scenario keywords and agent output text."""
    blob = (product_idea + " " + _output_blob(output)).lower()
    if not keywords:
        return 1.0
    hits = sum(1 for kw in keywords if kw.lower() in blob)
    return hits / len(keywords)


def _richness_planner(output: dict[str, Any]) -> float:
    score = 0.0
    drivers = (output.get("complexity_assessment") or {}).get("drivers") or []
    if len(drivers) >= 2:
        score += 0.35
    if len(drivers) >= 3:
        score += 0.15
    ctx = output.get("shared_context") or {}
    if len(ctx.get("assumptions") or []) >= 2:
        score += 0.25
    if len(ctx.get("technical_constraints") or []) >= 2:
        score += 0.25
    missing = output.get("missing_information") or []
    if missing and not any("tbd" in m.lower() for m in missing):
        score += 0.15
    return min(1.0, score)


def _richness_ba(output: dict[str, Any]) -> float:
    score = 0.0
    if len(output.get("functional_requirements") or []) >= 5:
        score += 0.35
    elif len(output.get("functional_requirements") or []) >= 3:
        score += 0.2
    stories = output.get("user_stories") or []
    if len(stories) >= 5:
        score += 0.35
    elif len(stories) >= 3:
        score += 0.2
    with_ac = [s for s in stories if len(s.get("acceptance_criteria") or []) >= 2]
    if len(with_ac) >= 2:
        score += 0.3
    return min(1.0, score)


def _richness_architect(output: dict[str, Any]) -> float:
    score = 0.0
    if len(output.get("services") or []) >= 2:
        score += 0.35
    elif len(output.get("services") or []) >= 1:
        score += 0.2
    if len(output.get("security_considerations") or []) >= 3:
        score += 0.35
    elif len(output.get("security_considerations") or []) >= 2:
        score += 0.2
    stack = output.get("tech_stack") or {}
    if len(stack) >= 3:
        score += 0.3
    return min(1.0, score)


def _completeness_score(issues: list[str]) -> float:
    if not issues:
        return 1.0
    return max(0.0, 1.0 - len(issues) * 0.2)


def _to_five(completeness: float, relevance: float, richness: float) -> float:
    raw = 0.45 * completeness + 0.35 * relevance + 0.20 * richness
    return round(max(1.0, min(5.0, 1.0 + raw * 4.0)), 2)


def score_planner_output(
    output: dict[str, Any],
    *,
    product_idea: str,
    domain_keywords: list[str],
) -> tuple[float, list[str]]:
    issues = evaluate_planner_output(output)
    drivers = (output.get("complexity_assessment") or {}).get("drivers") or []
    if len(drivers) < 2:
        issues.append("planner complexity drivers < 2")
    plan_fields = {
        "project_classification": output.get("project_classification"),
        "domain_analysis": output.get("domain_analysis"),
        "consultation_plan": output.get("consultation_plan"),
        "complexity_assessment": output.get("complexity_assessment"),
    }
    if any(m in _output_blob(plan_fields) for m in ("react", "kubernetes", "fastapi", "next.js")):
        issues.append("planner premature solutioning (stack in classification/plan)")
    relevance = keyword_relevance(product_idea, output, domain_keywords)
    score = _to_five(_completeness_score(issues), relevance, _richness_planner(output))
    return score, issues


def score_ba_output(
    output: dict[str, Any],
    planner: dict[str, Any] | None,
    *,
    product_idea: str,
    domain_keywords: list[str],
) -> tuple[float, list[str]]:
    issues = evaluate_ba_output(output, planner)
    stories = output.get("user_stories") or []
    weak_stories = [
        s.get("id")
        for s in stories
        if len(s.get("acceptance_criteria") or []) < 2
        or len((s.get("description") or "")) < 40
    ]
    if weak_stories:
        issues.append(f"ba weak user stories: {', '.join(weak_stories[:3])}")
    relevance = keyword_relevance(product_idea, output, domain_keywords)
    score = _to_five(_completeness_score(issues), relevance, _richness_ba(output))
    return score, issues


def score_architect_output(
    output: dict[str, Any],
    ba: dict[str, Any] | None,
    *,
    product_idea: str,
    domain_keywords: list[str],
) -> tuple[float, list[str]]:
    issues = evaluate_architect_output(output, ba)
    security = output.get("security_considerations") or []
    generic_sec = sum(
        1
        for s in security
        if re.search(r"jwt|tls|rbac", str(s).lower()) and len(str(s)) < 60
    )
    if len(security) >= 2 and generic_sec == len(security):
        issues.append("architect generic security boilerplate only")
    relevance = keyword_relevance(product_idea, output, domain_keywords)
    score = _to_five(_completeness_score(issues), relevance, _richness_architect(output))
    return score, issues


def detect_stub_pattern(outputs: dict[str, Any]) -> bool:
    blob = _output_blob(outputs)
    return sum(1 for m in _STUB_MARKERS if m in blob) >= 2


def aggregate_issue_patterns(all_issues: dict[str, list[str]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for issues in all_issues.values():
        for issue in issues:
            key = issue.split(":")[0].strip()[:60]
            counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items(), key=lambda x: -x[1]))
