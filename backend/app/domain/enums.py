"""
CONSULTAI Domain Enumerations
=============================
Purpose: Canonical string enums shared across persistence, API, and agents.
Why it exists: Prevents magic strings and drift between layers.
Dependencies: Python enum.
Future extension: Phase 2 agent types; billing plan enums.
"""

from enum import StrEnum


class UserRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class ProjectStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class JobStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    DEAD_LETTER = "dead_letter"
    CANCELLED = "cancelled"


class RunStatus(StrEnum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PARTIAL = "partial"


class AgentType(StrEnum):
    PLANNER = "planner"
    BUSINESS_ANALYST = "business_analyst"
    SYSTEM_ARCHITECT = "system_architect"
    BACKEND_LEAD = "backend_lead"
    FRONTEND_LEAD = "frontend_lead"
    QA_LEAD = "qa_lead"
    PROJECT_MANAGER = "project_manager"
    CTO_REVIEW = "cto_review"


class ExecutionStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    RETRYING = "retrying"


class ArtifactType(StrEnum):
    BRD = "brd"
    USER_STORIES = "user_stories"
    CONSULTATION_PLAN = "consultation_plan"
    SHARED_CONTEXT = "shared_context"
    ARCHITECTURE_DOC = "architecture_doc"
    DATABASE_SCHEMA = "database_schema"
    INFRASTRUCTURE_PLAN = "infrastructure_plan"
    SERVICE_DESIGN = "service_design"
    API_SPEC = "api_spec"
    BACKEND_ARCHITECTURE = "backend_architecture"
    FRONTEND_SPEC = "frontend_spec"
    FRONTEND_DESIGN = "frontend_design"
    SCREEN_HIERARCHY = "screen_hierarchy"
    COMPONENT_ARCHITECTURE = "component_architecture"
    TEST_STRATEGY = "test_strategy"
    TEST_PLAN = "test_plan"
    RISK_MATRIX = "risk_matrix"
    TEST_CASES = "test_cases"
    SPRINT_PLAN = "sprint_plan"
    DELIVERY_TIMELINE = "delivery_timeline"
    RESOURCE_ESTIMATES = "resource_estimates"
    CTO_REVIEW = "cto_review"
    CTO_RISK_ASSESSMENT = "cto_risk_assessment"
    FINAL_RECOMMENDATIONS = "final_recommendations"
    CONSULTATION_PACKAGE = "consultation_package"
    RAW_MARKDOWN = "raw_markdown"
    JSON_EXPORT = "json_export"
    # Sprint 4B specialist artifacts
    DOMAIN_MODELS = "domain_models"
    REPO_STRUCTURE = "repo_structure"
    MIGRATION_PLAN = "migration_plan"
    BACKEND_ROADMAP = "backend_roadmap"
    PAGE_INVENTORY = "page_inventory"
    USER_FLOWS = "user_flows"
    STATE_STRATEGY = "state_strategy"
    API_CONSUMPTION_PLAN = "api_consumption_plan"
    FRONTEND_ROADMAP = "frontend_roadmap"
    ACCEPTANCE_MATRIX = "acceptance_matrix"
    FUNCTIONAL_TESTS = "functional_tests"
    INTEGRATION_TESTS = "integration_tests"
    SECURITY_TESTS = "security_tests"
    PERFORMANCE_STRATEGY = "performance_strategy"
    QA_ROADMAP = "qa_roadmap"


GRAPH_VERSION_PHASE1 = "v1-phase1"
GRAPH_VERSION_PHASE2 = "v2-phase2-full"
GRAPH_VERSION_DISCOVERY = "v2-phase2-discovery"
GRAPH_VERSION_IMPLEMENTATION = "v2-phase2-implementation"

# Sprint 3: Planner → BA → Architect only (LLM quality validation)
PHASE2_DISCOVERY_AGENT_SEQUENCE: list[AgentType] = [
    AgentType.PLANNER,
    AgentType.BUSINESS_ANALYST,
    AgentType.SYSTEM_ARCHITECT,
]

# Sprint 4B: discovery + parallel implementation specialists
PHASE2_IMPLEMENTATION_AGENT_SEQUENCE: list[AgentType] = [
    AgentType.PLANNER,
    AgentType.BUSINESS_ANALYST,
    AgentType.SYSTEM_ARCHITECT,
    AgentType.BACKEND_LEAD,
    AgentType.FRONTEND_LEAD,
    AgentType.QA_LEAD,
    AgentType.PROJECT_MANAGER,
    AgentType.CTO_REVIEW,
]

# Phase 1 pipeline order
PHASE1_AGENT_SEQUENCE: list[AgentType] = [
    AgentType.BUSINESS_ANALYST,
    AgentType.SYSTEM_ARCHITECT,
    AgentType.CTO_REVIEW,
]

# Phase 2 full consulting pipeline (sequence_order 1–8)
PHASE2_AGENT_SEQUENCE: list[AgentType] = [
    AgentType.PLANNER,
    AgentType.BUSINESS_ANALYST,
    AgentType.SYSTEM_ARCHITECT,
    AgentType.BACKEND_LEAD,
    AgentType.FRONTEND_LEAD,
    AgentType.QA_LEAD,
    AgentType.PROJECT_MANAGER,
    AgentType.CTO_REVIEW,
]
