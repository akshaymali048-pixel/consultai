"""
CONSULTAI Artifact Builders — Discovery Agents (Sprint 3)
=======================================================
Purpose: Convert validated Pydantic outputs into versioned agent artifacts.
Why it exists: LLM content must drive markdown, not stub fixture text.
Dependencies: PlannerOutput, BusinessAnalystOutput, SystemArchitectOutput.
Future extension: Per-agent builder modules as pipeline grows.
"""

from typing import Any

from pydantic import BaseModel

from app.agents.schemas.backend_lead import BackendLeadOutput
from app.agents.schemas.business_analyst import BusinessAnalystOutput
from app.agents.schemas.cto_review import CTOReviewOutput
from app.agents.schemas.frontend_lead import FrontendLeadOutput
from app.agents.schemas.planner import PlannerOutput
from app.agents.schemas.project_manager import ProjectManagerOutput
from app.agents.schemas.qa_lead import QALeadOutput
from app.agents.schemas.system_architect import SystemArchitectOutput
from app.domain.enums import AgentType, ArtifactType

DISCOVERY_LLM_AGENTS: frozenset[AgentType] = frozenset(
    {
        AgentType.PLANNER,
        AgentType.BUSINESS_ANALYST,
        AgentType.SYSTEM_ARCHITECT,
    }
)

IMPLEMENTATION_LLM_AGENTS: frozenset[AgentType] = frozenset(
    {
        AgentType.BACKEND_LEAD,
        AgentType.FRONTEND_LEAD,
        AgentType.QA_LEAD,
    }
)

DELIVERY_LLM_AGENTS: frozenset[AgentType] = frozenset(
    {
        AgentType.PROJECT_MANAGER,
        AgentType.CTO_REVIEW,
    }
)

LLM_ARTIFACT_AGENTS = DISCOVERY_LLM_AGENTS | IMPLEMENTATION_LLM_AGENTS | DELIVERY_LLM_AGENTS

IMPLEMENTATION_SPECIALIST_ARTIFACT_TYPES: frozenset[ArtifactType] = frozenset(
    {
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
    }
)


def build_artifacts_for_agent(agent_type: AgentType, output: BaseModel) -> list[dict[str, Any]]:
    """Build artifact dicts for persistence from validated agent output."""
    if agent_type == AgentType.PLANNER:
        assert isinstance(output, PlannerOutput)
        return _build_planner_artifacts(output)
    if agent_type == AgentType.BUSINESS_ANALYST:
        assert isinstance(output, BusinessAnalystOutput)
        return _build_ba_artifacts(output)
    if agent_type == AgentType.SYSTEM_ARCHITECT:
        assert isinstance(output, SystemArchitectOutput)
        return _build_architect_artifacts(output)
    if agent_type == AgentType.BACKEND_LEAD:
        assert isinstance(output, BackendLeadOutput)
        return _build_backend_artifacts(output)
    if agent_type == AgentType.FRONTEND_LEAD:
        assert isinstance(output, FrontendLeadOutput)
        return _build_frontend_artifacts(output)
    if agent_type == AgentType.QA_LEAD:
        assert isinstance(output, QALeadOutput)
        return _build_qa_artifacts(output)
    if agent_type == AgentType.PROJECT_MANAGER:
        assert isinstance(output, ProjectManagerOutput)
        return _build_pm_artifacts(output)
    if agent_type == AgentType.CTO_REVIEW:
        assert isinstance(output, CTOReviewOutput)
        return _build_cto_artifacts(output)
    raise ValueError(f"No LLM artifact builder for agent type: {agent_type}")


def _build_planner_artifacts(output: PlannerOutput) -> list[dict[str, Any]]:
    data = output.model_dump()
    plan = output.consultation_plan
    plan_md = (
        "# Consultation Plan\n\n"
        "## Objectives\n"
        + "\n".join(f"- {o}" for o in plan.objectives)
        + "\n\n## Phases\n"
        + "\n".join(f"- {p}" for p in plan.phases)
        + "\n\n## Deliverables\n"
        + "\n".join(f"- {d}" for d in plan.deliverables)
        + "\n\n## Constraints\n"
        + "\n".join(f"- {c}" for c in plan.constraints)
    )
    ctx = output.shared_context
    context_md = (
        "# Shared Context Package\n\n"
        "## Assumptions\n"
        + "\n".join(f"- {a}" for a in ctx.assumptions)
        + "\n\n## Technical Constraints\n"
        + "\n".join(f"- {t}" for t in ctx.technical_constraints)
        + "\n\n## NFR Hints\n"
        + "\n".join(f"- {n}" for n in ctx.nfr_hints)
    )
    if ctx.glossary:
        context_md += "\n\n## Glossary\n" + "\n".join(f"- **{k}**: {v}" for k, v in ctx.glossary.items())
    return [
        {
            "artifact_type": ArtifactType.CONSULTATION_PLAN.value,
            "title": "Consultation Plan",
            "content_markdown": plan_md,
            "structured_data": {
                "consultation_plan": plan.model_dump(),
                "project_classification": output.project_classification.model_dump(),
                "complexity_assessment": output.complexity_assessment.model_dump(),
                "domain_analysis": output.domain_analysis.model_dump(),
                "missing_information": output.missing_information,
            },
        },
        {
            "artifact_type": ArtifactType.SHARED_CONTEXT.value,
            "title": "Shared Context",
            "content_markdown": context_md,
            "structured_data": ctx.model_dump(),
        },
    ]


def _build_ba_artifacts(output: BusinessAnalystOutput) -> list[dict[str, Any]]:
    data = output.model_dump()
    brd_md = (
        "# Business Requirements Document\n\n"
        "## Executive Summary\n\n"
        f"{output.brd_summary}\n\n"
        "## Functional Requirements\n"
        + "\n".join(f"- {r}" for r in output.functional_requirements)
        + "\n\n## Non-Functional Requirements\n"
        + "\n".join(f"- {r}" for r in output.non_functional_requirements)
        + "\n\n## Stakeholder Requirements\n"
        + "\n".join(f"- {r}" for r in output.stakeholder_requirements)
    )
    if output.acceptance_criteria_global:
        brd_md += "\n\n## Global Acceptance Criteria\n" + "\n".join(
            f"- {c}" for c in output.acceptance_criteria_global
        )
    stories_md = "# User Story Backlog\n\n" + "\n\n".join(
        f"### {s.id}: {s.title} ({s.priority})\n{s.description}\n\n**Acceptance criteria:**\n"
        + "\n".join(f"- {c}" for c in s.acceptance_criteria)
        for s in output.user_stories
    )
    return [
        {
            "artifact_type": ArtifactType.BRD.value,
            "title": "Business Requirements Document",
            "content_markdown": brd_md,
            "structured_data": data,
        },
        {
            "artifact_type": ArtifactType.USER_STORIES.value,
            "title": "User Story Backlog",
            "content_markdown": stories_md,
            "structured_data": {"user_stories": [s.model_dump() for s in output.user_stories]},
        },
    ]


def _build_architect_artifacts(output: SystemArchitectOutput) -> list[dict[str, Any]]:
    data = output.model_dump()
    stack_md = "\n".join(f"- **{k}**: {v}" for k, v in output.tech_stack.items())
    services_md = "\n\n".join(
        f"### {s.name}\n{s.responsibility}\nInterfaces: {', '.join(s.interfaces)}"
        for s in output.services
    )
    arch_md = (
        f"# Architecture Document\n\n{output.architecture_overview}\n\n"
        f"## Technology Stack\n{stack_md}\n\n"
        f"## Services\n{services_md}\n\n"
        f"## Scalability Considerations\n\n{output.scalability_plan}\n\n"
        f"## Security Considerations\n"
        + "\n".join(f"- {s}" for s in output.security_considerations)
    )
    db_md = f"# Database Design\n\n{output.database_schema_description}"
    infra_md = "# Infrastructure Plan\n\n" + "\n".join(
        f"- {r}" for r in output.infrastructure_recommendations
    )
    return [
        {
            "artifact_type": ArtifactType.ARCHITECTURE_DOC.value,
            "title": "Architecture Document",
            "content_markdown": arch_md,
            "structured_data": data,
        },
        {
            "artifact_type": ArtifactType.DATABASE_SCHEMA.value,
            "title": "Database Design",
            "content_markdown": db_md,
            "structured_data": {"description": output.database_schema_description},
        },
        {
            "artifact_type": ArtifactType.INFRASTRUCTURE_PLAN.value,
            "title": "Infrastructure Plan",
            "content_markdown": infra_md,
            "structured_data": {"recommendations": output.infrastructure_recommendations},
        },
    ]


def _build_backend_artifacts(output: BackendLeadOutput) -> list[dict[str, Any]]:
    ep_table = "\n".join(
        f"| {e.method} | {e.path} | {e.description} | {', '.join(e.related_story_ids)} |"
        for e in output.endpoints
    )
    api_md = (
        f"# API Specification\n\n{output.api_summary}\n\n"
        "## Endpoints\n\n| Method | Path | Description | Stories |\n|--------|------|-------------|--------|\n"
        + ep_table
        + f"\n\n## Authentication\n\n{output.authentication_strategy}\n\n"
        f"## Data Flow\n\n{output.data_flow_summary}"
    )
    svc_md = "# Service Design\n\n" + "\n\n".join(
        f"### {s.name}\n{s.responsibility}\nInterfaces: {', '.join(s.interfaces)}"
        for s in output.service_design
    )
    domain_md = "# Domain Models\n\n" + "\n\n".join(
        f"### {d.name}\n{d.description}\n**Attributes:** {', '.join(d.key_attributes)}\n"
        f"**Relationships:** {', '.join(d.relationships)}"
        for d in output.domain_models
    )
    repo_md = "# Repository Structure\n\n" + "\n".join(
        f"- `{r.path}` — {r.responsibility} (entities: {', '.join(r.owns_entities)})"
        for r in output.repository_structure
    )
    mig_md = "# Database Migration Plan\n\n" + "\n".join(
        f"{m.order}. **{m.name}** — {m.description}\n   Tables: {', '.join(m.tables_affected)}"
        for m in sorted(output.migration_plan, key=lambda x: x.order)
    )
    road_md = "# Backend Delivery Roadmap\n\n" + "\n\n".join(
        f"## {p.name} ({p.duration_weeks} weeks)\n" + "\n".join(f"- {g}" for g in p.goals)
        for p in output.backend_roadmap
    )
    data = output.model_dump()
    return [
        {"artifact_type": ArtifactType.API_SPEC.value, "title": "API Specification", "content_markdown": api_md, "structured_data": {"endpoints": data["endpoints"], "api_summary": output.api_summary}},
        {"artifact_type": ArtifactType.SERVICE_DESIGN.value, "title": "Service Design", "content_markdown": svc_md, "structured_data": {"service_design": data["service_design"]}},
        {"artifact_type": ArtifactType.DOMAIN_MODELS.value, "title": "Domain Models", "content_markdown": domain_md, "structured_data": {"domain_models": data["domain_models"]}},
        {"artifact_type": ArtifactType.REPO_STRUCTURE.value, "title": "Repository Structure", "content_markdown": repo_md, "structured_data": {"repository_structure": data["repository_structure"]}},
        {"artifact_type": ArtifactType.MIGRATION_PLAN.value, "title": "Database Migration Plan", "content_markdown": mig_md, "structured_data": {"migration_plan": data["migration_plan"]}},
        {"artifact_type": ArtifactType.BACKEND_ROADMAP.value, "title": "Backend Delivery Roadmap", "content_markdown": road_md, "structured_data": {"backend_roadmap": data["backend_roadmap"]}},
    ]


def _build_frontend_artifacts(output: FrontendLeadOutput) -> list[dict[str, Any]]:
    pages_md = "# Page Inventory\n\n" + "\n".join(
        f"- **{p.name}** (`{p.id}`) — `{p.route}` — role: {p.primary_role} — stories: {', '.join(p.related_story_ids)}"
        for p in output.page_inventory
    )
    flows_md = "# User Flow Mapping\n\n" + "\n\n".join(
        f"## {f.name} (`{f.id}`)\nEntry: `{f.entry_screen_id}`\n"
        + "\n".join(f"{i + 1}. {s}" for i, s in enumerate(f.steps))
        + f"\nStories: {', '.join(f.related_story_ids)}"
        for f in output.user_flows
    )
    comp_md = "# Component Hierarchy\n\n" + "\n".join(
        f"- **{c.name}** (parent: {c.parent or 'root'}) — {c.responsibility}" for c in output.component_hierarchy
    )
    state_md = f"# State Management Strategy\n\n{output.state_management_strategy}\n\n## Design System\n\n{output.design_system_notes}\n\n## UX Principles\n\n{output.ux_principles}"
    api_md = "# API Consumption Plan\n\n" + "\n".join(
        f"### {a.screen_or_flow_id}\nEndpoints: {', '.join(a.endpoints_used)}\n{a.caching_notes}"
        for a in output.api_consumption_plan
    )
    road_md = "# Frontend Delivery Roadmap\n\n" + "\n\n".join(
        f"## {p.name} ({p.duration_weeks} weeks)\n" + "\n".join(f"- {g}" for g in p.goals)
        for p in output.frontend_roadmap
    )
    data = output.model_dump()
    return [
        {"artifact_type": ArtifactType.PAGE_INVENTORY.value, "title": "Page Inventory", "content_markdown": pages_md, "structured_data": {"page_inventory": data["page_inventory"]}},
        {"artifact_type": ArtifactType.USER_FLOWS.value, "title": "User Flow Mapping", "content_markdown": flows_md, "structured_data": {"user_flows": data["user_flows"]}},
        {"artifact_type": ArtifactType.COMPONENT_ARCHITECTURE.value, "title": "Component Hierarchy", "content_markdown": comp_md, "structured_data": {"component_hierarchy": data["component_hierarchy"]}},
        {"artifact_type": ArtifactType.STATE_STRATEGY.value, "title": "State Management Strategy", "content_markdown": state_md, "structured_data": {"state_management_strategy": output.state_management_strategy}},
        {"artifact_type": ArtifactType.API_CONSUMPTION_PLAN.value, "title": "API Consumption Plan", "content_markdown": api_md, "structured_data": {"api_consumption_plan": data["api_consumption_plan"]}},
        {"artifact_type": ArtifactType.FRONTEND_ROADMAP.value, "title": "Frontend Delivery Roadmap", "content_markdown": road_md, "structured_data": {"frontend_roadmap": data["frontend_roadmap"]}},
    ]


def _build_qa_artifacts(output: QALeadOutput) -> list[dict[str, Any]]:
    matrix_md = "# Acceptance Test Matrix\n\n" + "\n".join(
        f"| {r.story_id} | {r.criterion} | {r.test_level} | {r.priority} |"
        for r in output.acceptance_test_matrix
    )
    if matrix_md == "# Acceptance Test Matrix\n\n":
        matrix_md += "\n(none)"

    def _cases_md(title: str, cases: list) -> str:
        return f"# {title}\n\n" + "\n\n".join(
            f"### {t['id']}: {t['title']}\n**Steps:**\n" + "\n".join(f"- {s}" for s in t["steps"])
            + f"\n**Expected:** {t['expected_result']}"
            for t in cases
        )

    perf = output.performance_test_strategy
    perf_md = (
        f"# Performance Test Strategy\n\n{perf.summary}\n\n## Targets\n"
        + "\n".join(f"- {t}" for t in perf.targets)
        + "\n\n## Tools\n"
        + "\n".join(f"- {t}" for t in perf.tools)
    )
    road_md = "# QA Delivery Roadmap\n\n" + "\n\n".join(
        f"## {p.name} ({p.duration_weeks} weeks)\n" + "\n".join(f"- {g}" for g in p.goals)
        for p in output.qa_roadmap
    )
    data = output.model_dump()
    return [
        {"artifact_type": ArtifactType.ACCEPTANCE_MATRIX.value, "title": "Acceptance Test Matrix", "content_markdown": matrix_md, "structured_data": {"acceptance_test_matrix": data["acceptance_test_matrix"]}},
        {"artifact_type": ArtifactType.FUNCTIONAL_TESTS.value, "title": "Functional Test Cases", "content_markdown": _cases_md("Functional Test Cases", data["functional_test_cases"]), "structured_data": {"functional_test_cases": data["functional_test_cases"]}},
        {"artifact_type": ArtifactType.INTEGRATION_TESTS.value, "title": "Integration Test Cases", "content_markdown": _cases_md("Integration Test Cases", data["integration_test_cases"]), "structured_data": {"integration_test_cases": data["integration_test_cases"]}},
        {"artifact_type": ArtifactType.SECURITY_TESTS.value, "title": "Security Test Cases", "content_markdown": _cases_md("Security Test Cases", data["security_test_cases"]), "structured_data": {"security_test_cases": data["security_test_cases"]}},
        {"artifact_type": ArtifactType.PERFORMANCE_STRATEGY.value, "title": "Performance Test Strategy", "content_markdown": perf_md, "structured_data": {"performance_test_strategy": data["performance_test_strategy"]}},
        {"artifact_type": ArtifactType.QA_ROADMAP.value, "title": "QA Delivery Roadmap", "content_markdown": road_md, "structured_data": {"qa_roadmap": data["qa_roadmap"]}},
    ]


def _build_pm_artifacts(output: ProjectManagerOutput) -> list[dict[str, Any]]:
    data = output.model_dump()
    sprints_md = "# Sprint Plan\n\n" + output.sprint_plan_summary + "\n\n" + "\n\n".join(
        f"## {s.name} ({s.duration_weeks} weeks)\n" + "\n".join(f"- {g}" for g in s.goals)
        for s in output.sprints
    )
    timeline_md = "# Delivery Timeline\n\n" + "\n".join(f"- {p}" for p in output.delivery_phases)
    timeline_md += f"\n\n**Total estimated duration:** {output.total_estimated_weeks} weeks"
    resources_md = "# Resource Estimates\n\n" + "\n".join(
        f"- **{role}**: {fte}" for role, fte in output.resource_roles.items()
    )
    return [
        {
            "artifact_type": ArtifactType.SPRINT_PLAN.value,
            "title": "Sprint Plan",
            "content_markdown": sprints_md,
            "structured_data": data,
        },
        {
            "artifact_type": ArtifactType.DELIVERY_TIMELINE.value,
            "title": "Delivery Timeline",
            "content_markdown": timeline_md,
            "structured_data": {
                "delivery_phases": output.delivery_phases,
                "total_estimated_weeks": output.total_estimated_weeks,
            },
        },
        {
            "artifact_type": ArtifactType.RESOURCE_ESTIMATES.value,
            "title": "Resource Estimates",
            "content_markdown": resources_md,
            "structured_data": output.resource_roles,
        },
    ]


def _build_cto_artifacts(output: CTOReviewOutput) -> list[dict[str, Any]]:
    data = output.model_dump()

    def _issues_md(title: str, issues: list) -> str:
        if not issues:
            return f"## {title}\n\nNone identified."
        return f"## {title}\n\n" + "\n\n".join(
            f"- **[{i['severity']}]** {i['category']}: {i['description']}"
            for i in issues
        )

    review_md = (
        f"# CTO Final Review\n\n{output.review_summary}\n\n"
        f"**Overall readiness:** {output.overall_readiness}\n\n"
        + _issues_md("Contradictions", data["contradictions"])
        + "\n\n"
        + _issues_md("Missing requirements", data["missing_requirements"])
        + "\n\n## Recommendations\n"
        + "\n".join(f"- {r}" for r in output.recommendations)
    )
    return [
        {
            "artifact_type": ArtifactType.CTO_REVIEW.value,
            "title": "CTO Final Review",
            "content_markdown": review_md,
            "structured_data": data,
        },
        {
            "artifact_type": ArtifactType.CTO_RISK_ASSESSMENT.value,
            "title": "CTO Risk Assessment",
            "content_markdown": f"# Risk Assessment\n\n{output.risk_assessment}",
            "structured_data": {"risk_assessment": output.risk_assessment},
        },
        {
            "artifact_type": ArtifactType.FINAL_RECOMMENDATIONS.value,
            "title": "Final Recommendations",
            "content_markdown": "# Recommendations\n\n"
            + "\n".join(f"- {r}" for r in output.recommendations),
            "structured_data": {"recommendations": output.recommendations},
        },
    ]
