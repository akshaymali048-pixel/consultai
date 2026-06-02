"""Sprint 3.5 scoring helpers."""

from app.agents.evaluation.scoring import score_planner_output


def test_planner_score_penalizes_empty_assumptions():
    output = {
        "project_classification": {"project_type": "x", "domain": "y", "target_audience": "z"},
        "complexity_assessment": {"tier": "low", "drivers": ["a"], "estimated_effort_band": "4w"},
        "domain_analysis": {"industry": "y", "regulatory_notes": [], "integration_landscape": []},
        "consultation_plan": {"objectives": ["o"], "phases": ["p"], "deliverables": ["d"]},
        "shared_context": {"assumptions": [], "technical_constraints": []},
    }
    score, issues = score_planner_output(
        output, product_idea="hospital patient scheduling", domain_keywords=["hospital", "patient"]
    )
    assert issues
    assert score < 4.0
