"""Sprint 3.6 OpenAI rubric scoring."""

from app.agents.evaluation.openai_scoring import (
    agent_average,
    score_planner_categories,
)


def test_planner_categories_average_in_range():
    output = {
        "project_classification": {"project_type": "saas", "domain": "crm", "target_audience": "sales"},
        "complexity_assessment": {"tier": "high", "drivers": ["a", "b", "c"], "estimated_effort_band": "12w"},
        "domain_analysis": {"industry": "crm", "regulatory_notes": ["gdpr"], "integration_landscape": []},
        "consultation_plan": {"objectives": ["o"], "phases": ["p"], "deliverables": ["d"], "constraints": []},
        "shared_context": {
            "assumptions": ["B2B sales teams"],
            "technical_constraints": ["multi-tenant"],
            "nfr_hints": ["availability"],
        },
        "missing_information": ["CRM data migration scope?"],
    }
    cats = score_planner_categories(
        output,
        product_idea="B2B CRM for sales teams with pipeline and GDPR",
        domain_keywords=["crm", "sales", "gdpr", "pipeline"],
    )
    assert agent_average(cats) >= 3.5
