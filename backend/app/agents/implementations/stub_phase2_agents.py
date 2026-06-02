"""
CONSULTAI Phase 2 Stub Agents
=============================
Purpose: Schema-valid stub outputs for Planner through PM agents.
Why it exists: End-to-end Phase 2 pipeline without LLM API keys.
Dependencies: BaseAgent, Phase 2 schemas.
Future extension: Replaced by LLMAgent in llm execution mode.
"""

from app.agents.artifacts.builders import build_artifacts_for_agent
from app.agents.interfaces.base_agent import AgentContext, AgentResult, BaseAgent
from app.agents.schemas.backend_lead import (
    ApiEndpoint,
    BackendLeadOutput,
    DomainEntity,
    MigrationStep,
    RepositoryModule,
    ServiceDesignItem,
)
from app.agents.schemas.delivery import DeliveryPhase
from app.agents.schemas.frontend_lead import (
    ApiConsumptionItem,
    ComponentNode,
    FrontendLeadOutput,
    PageInventoryItem,
    UserFlow,
)
from app.agents.schemas.planner import (
    ComplexityAssessment,
    ConsultationPlan,
    DomainAnalysis,
    PlannerOutput,
    ProjectClassification,
    SharedContextPackage,
)
from app.agents.schemas.project_manager import ProjectManagerOutput, SprintItem
from app.agents.schemas.qa_lead import (
    AcceptanceMatrixRow,
    PerformanceTestStrategy,
    QALeadOutput,
    RiskItem,
    TestCase,
)
from app.domain.enums import AgentType, ArtifactType


class StubPlannerAgent(BaseAgent[PlannerOutput]):
    agent_type = AgentType.PLANNER
    output_schema = PlannerOutput

    def execute(self, context: AgentContext) -> AgentResult:
        output = PlannerOutput(
            project_classification=ProjectClassification(
                project_type="b2c_saas",
                domain="food_delivery",
                target_audience="campus_students",
            ),
            complexity_assessment=ComplexityAssessment(
                tier="medium",
                drivers=["multi-tenant ordering", "real-time tracking"],
                estimated_effort_band="12-16 weeks",
            ),
            domain_analysis=DomainAnalysis(
                industry="hospitality_tech",
                regulatory_notes=["food safety labeling"],
                integration_landscape=["payment_gateway", "maps_api"],
            ),
            consultation_plan=ConsultationPlan(
                objectives=["Define MVP scope", "Produce implementation-ready package"],
                phases=["Discovery", "Architecture", "Delivery planning"],
                deliverables=["BRD", "Architecture", "API spec", "Sprint plan", "CTO review"],
            ),
            shared_context=SharedContextPackage(
                assumptions=[f"Product: {context.title}"],
                technical_constraints=["PostgreSQL", "REST API", "Next.js frontend"],
                nfr_hints=["p95 API latency < 300ms", "99.9% availability target"],
            ),
            missing_information=["Preferred payment provider"],
            planning_metadata={"stub": True, "execution_strategy": "full_pipeline"},
        )
        data = output.model_dump()
        return AgentResult(
            agent_type=self.agent_type,
            output=data,
            token_usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            artifacts=[
                {
                    "artifact_type": ArtifactType.CONSULTATION_PLAN.value,
                    "title": "Consultation Plan",
                    "content_markdown": "# Consultation Plan\n\n" + "\n".join(f"- {o}" for o in output.consultation_plan.objectives),
                    "structured_data": output.consultation_plan.model_dump(),
                },
                {
                    "artifact_type": ArtifactType.SHARED_CONTEXT.value,
                    "title": "Shared Context",
                    "content_markdown": "# Shared Context\n\n" + "\n".join(output.shared_context.assumptions),
                    "structured_data": output.shared_context.model_dump(),
                },
            ],
        )


class StubBackendLeadAgent(BaseAgent[BackendLeadOutput]):
    agent_type = AgentType.BACKEND_LEAD
    output_schema = BackendLeadOutput

    def execute(self, context: AgentContext) -> AgentResult:
        output = BackendLeadOutput(
            api_summary=(
                f"[STUB] Contract-first REST API for {context.title}. "
                "Covers authentication, core domain resources, exports, and audit trails "
                "with tenant-scoped access and idempotent writes where required."
            ),
            endpoints=[
                ApiEndpoint(method="POST", path="/v1/auth/login", description="Authenticate user", related_story_ids=["US-001"]),
                ApiEndpoint(method="GET", path="/v1/projects", description="List projects", related_story_ids=["US-002"]),
                ApiEndpoint(method="POST", path="/v1/projects", description="Create project", related_story_ids=["US-002"]),
                ApiEndpoint(method="POST", path="/v1/estimates", description="Create estimate", related_story_ids=["US-003"]),
                ApiEndpoint(method="GET", path="/v1/estimates/{id}", description="Get estimate", related_story_ids=["US-003"]),
                ApiEndpoint(method="POST", path="/v1/imports/boq", description="Import BoQ file", related_story_ids=["US-004"]),
                ApiEndpoint(method="GET", path="/v1/rates", description="List rate library", related_story_ids=["US-005"]),
                ApiEndpoint(method="POST", path="/v1/exports", description="Export estimate", related_story_ids=["US-006"]),
            ],
            service_design=[
                ServiceDesignItem(name="api-gateway", responsibility="Routing and auth", interfaces=["REST API"]),
                ServiceDesignItem(name="estimation-service", responsibility="BoQ and recalc", interfaces=["REST API"]),
                ServiceDesignItem(name="integration-service", responsibility="ERP connectors", interfaces=["REST API"]),
            ],
            domain_models=[
                DomainEntity(name="User", description="Platform user", key_attributes=["id", "email"], relationships=["Tenant"]),
                DomainEntity(name="Tenant", description="Customer org", key_attributes=["id", "name"], relationships=["Project"]),
                DomainEntity(name="Project", description="Construction project", key_attributes=["id", "code"], relationships=["Estimate"]),
                DomainEntity(name="Estimate", description="Cost estimate", key_attributes=["id", "version"], relationships=["BoQLine"]),
                DomainEntity(name="BoQLine", description="Quantity line", key_attributes=["id", "quantity"], relationships=[]),
            ],
            repository_structure=[
                RepositoryModule(path="src/modules/auth", responsibility="Auth module", owns_entities=["User"]),
                RepositoryModule(path="src/modules/estimates", responsibility="Estimation domain", owns_entities=["Estimate", "BoQLine"]),
            ],
            migration_plan=[
                MigrationStep(order=1, name="core_tenancy", description="Tenants and users", tables_affected=["tenants", "users"]),
                MigrationStep(order=2, name="estimates", description="Projects and estimates", tables_affected=["projects", "estimates"]),
                MigrationStep(order=3, name="boq_lines", description="BoQ import tables", tables_affected=["boq_lines"]),
            ],
            authentication_strategy="JWT access tokens with refresh rotation and RBAC",
            data_flow_summary="Client → API Gateway → domain services → PostgreSQL",
            backend_roadmap=[
                DeliveryPhase(name="Foundation", goals=["Auth", "Tenancy"], duration_weeks=4),
                DeliveryPhase(name="Estimation MVP", goals=["BoQ import", "Recalc"], duration_weeks=6),
            ],
        )
        return AgentResult(
            agent_type=self.agent_type,
            output=output.model_dump(),
            token_usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            artifacts=build_artifacts_for_agent(self.agent_type, output),
        )


class StubFrontendLeadAgent(BaseAgent[FrontendLeadOutput]):
    agent_type = AgentType.FRONTEND_LEAD
    output_schema = FrontendLeadOutput

    def execute(self, context: AgentContext) -> AgentResult:
        output = FrontendLeadOutput(
            ux_principles="Estimator-first workflows with dense data tables and guided imports",
            design_system_notes="Next.js App Router, Tailwind, shadcn/ui data tables",
            page_inventory=[
                PageInventoryItem(id="dashboard", name="Dashboard", route="/dashboard", primary_role="estimator", related_story_ids=["US-001"]),
                PageInventoryItem(id="projects", name="Projects", route="/projects", primary_role="pm", related_story_ids=["US-002"]),
                PageInventoryItem(id="estimate", name="Estimate Editor", route="/estimates/{id}", primary_role="estimator", related_story_ids=["US-003"]),
                PageInventoryItem(id="import", name="BoQ Import", route="/imports", primary_role="estimator", related_story_ids=["US-004"]),
                PageInventoryItem(id="rates", name="Rate Library", route="/rates", primary_role="estimator", related_story_ids=["US-005"]),
            ],
            user_flows=[
                UserFlow(id="flow-import", name="Import BoQ", steps=["Open import", "Upload file", "Map columns", "Review lines"], entry_screen_id="import", related_story_ids=["US-004"]),
                UserFlow(id="flow-estimate", name="Build estimate", steps=["Select project", "Add lines", "Apply rates", "Recalculate"], entry_screen_id="projects", related_story_ids=["US-003"]),
                UserFlow(id="flow-export", name="Export bid", steps=["Open estimate", "Choose format", "Download"], entry_screen_id="estimate", related_story_ids=["US-006"]),
            ],
            component_hierarchy=[
                ComponentNode(name="AppShell", parent=None, responsibility="Layout and nav"),
                ComponentNode(name="DataTable", parent="AppShell", responsibility="BoQ grid"),
                ComponentNode(name="ImportWizard", parent="AppShell", responsibility="File upload steps"),
                ComponentNode(name="EstimateSummary", parent="AppShell", responsibility="Totals panel"),
                ComponentNode(name="RatePicker", parent="DataTable", responsibility="Rate selection"),
            ],
            state_management_strategy="TanStack Query for server state; Zustand for draft estimate edits",
            api_consumption_plan=[
                ApiConsumptionItem(screen_or_flow_id="import", endpoints_used=["imports.boq"], caching_notes="Invalidate estimates on success"),
                ApiConsumptionItem(screen_or_flow_id="estimate", endpoints_used=["estimates.detail", "estimates.recalc"], caching_notes="Poll recalc status"),
            ],
            frontend_roadmap=[
                DeliveryPhase(name="Shell & auth", goals=["Login", "RBAC nav"], duration_weeks=3),
                DeliveryPhase(name="Estimator UX", goals=["BoQ import", "Editor"], duration_weeks=5),
            ],
        )
        return AgentResult(
            agent_type=self.agent_type,
            output=output.model_dump(),
            token_usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            artifacts=build_artifacts_for_agent(self.agent_type, output),
        )


class StubQALeadAgent(BaseAgent[QALeadOutput]):
    agent_type = AgentType.QA_LEAD
    output_schema = QALeadOutput

    def execute(self, context: AgentContext) -> AgentResult:
        output = QALeadOutput(
            test_strategy_summary=f"[STUB] Risk-based testing for {context.title} across API, UI, and tenant isolation",
            acceptance_test_matrix=[
                AcceptanceMatrixRow(story_id="US-001", criterion="User can sign in", test_level="e2e", priority="high"),
                AcceptanceMatrixRow(story_id="US-002", criterion="User can manage projects", test_level="integration", priority="high"),
                AcceptanceMatrixRow(story_id="US-003", criterion="Estimate recalculates under 5s", test_level="performance", priority="critical"),
            ],
            functional_test_cases=[
                TestCase(id="TC-F001", title="Login success", category="functional", steps=["Given valid user", "When login", "Then token issued"], expected_result="200 with tokens", related_story_ids=["US-001"]),
                TestCase(id="TC-F002", title="Create project", category="functional", steps=["Given estimator", "When POST project", "Then listed"], expected_result="Project visible", related_story_ids=["US-002"]),
                TestCase(id="TC-F003", title="Import BoQ", category="functional", steps=["Given PDF", "When upload", "Then lines parsed"], expected_result="Lines in estimate", related_story_ids=["US-004"]),
                TestCase(id="TC-F004", title="Recalc estimate", category="functional", steps=["Given lines", "When recalc", "Then totals update"], expected_result="Totals match rates", related_story_ids=["US-003"]),
                TestCase(id="TC-F005", title="Export CSV", category="functional", steps=["Given estimate", "When export", "Then file downloads"], expected_result="Valid CSV", related_story_ids=["US-006"]),
            ],
            integration_test_cases=[
                TestCase(id="TC-I001", title="ERP webhook", category="integration", steps=["Given connector", "When sync", "Then audit log"], expected_result="Synced", related_story_ids=[]),
                TestCase(id="TC-I002", title="Tenant isolation", category="integration", steps=["Given two tenants", "When query", "Then no leak"], expected_result="403 cross-tenant", related_story_ids=[]),
                TestCase(id="TC-I003", title="Rate library API", category="integration", steps=["Given rates", "When apply", "Then line prices"], expected_result="Updated lines", related_story_ids=["US-005"]),
            ],
            security_test_cases=[
                TestCase(id="TC-S001", title="RBAC enforcement", category="security", steps=["Given viewer role", "When delete", "Then denied"], expected_result="403", related_story_ids=[]),
                TestCase(id="TC-S002", title="Audit trail immutability", category="security", steps=["Given bid submit", "When tamper log", "Then rejected"], expected_result="Audit preserved", related_story_ids=[]),
            ],
            performance_test_strategy=PerformanceTestStrategy(
                summary="Load test recalc and import paths",
                targets=["p95 recalc < 5s for medium BoQ", "99.5% uptime SLO"],
                tools=["k6", "Locust"],
            ),
            qa_roadmap=[
                DeliveryPhase(name="Test foundation", goals=["CI smoke", "Contract tests"], duration_weeks=2),
                DeliveryPhase(name="Hardening", goals=["Security suite", "Perf baseline"], duration_weeks=3),
            ],
            risks=[
                RiskItem(id="R1", description="BoQ parse failures on malformed PDFs", severity="high", likelihood="medium"),
            ],
        )
        return AgentResult(
            agent_type=self.agent_type,
            output=output.model_dump(),
            token_usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            artifacts=build_artifacts_for_agent(self.agent_type, output),
        )


class StubProjectManagerAgent(BaseAgent[ProjectManagerOutput]):
    agent_type = AgentType.PROJECT_MANAGER
    output_schema = ProjectManagerOutput

    def execute(self, context: AgentContext) -> AgentResult:
        output = ProjectManagerOutput(
            sprint_plan_summary=f"[STUB] Delivery plan for {context.title}",
            sprints=[
                SprintItem(name="Sprint 1 — Foundation", goals=["Auth", "Project CRUD"], duration_weeks=2),
                SprintItem(name="Sprint 2 — Orders MVP", goals=["Order flow", "Notifications"], duration_weeks=2),
            ],
            delivery_phases=["MVP", "Beta", "GA"],
            resource_roles={"backend": "1 FTE", "frontend": "1 FTE", "qa": "0.5 FTE"},
            total_estimated_weeks=12,
        )
        data = output.model_dump()
        return AgentResult(
            agent_type=self.agent_type,
            output=data,
            token_usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            artifacts=[
                {
                    "artifact_type": ArtifactType.SPRINT_PLAN.value,
                    "title": "Sprint Plan",
                    "content_markdown": f"# Sprint Plan\n\n{output.sprint_plan_summary}",
                    "structured_data": data,
                },
                {
                    "artifact_type": ArtifactType.DELIVERY_TIMELINE.value,
                    "title": "Delivery Timeline",
                    "content_markdown": "# Phases\n\n" + "\n".join(f"- {p}" for p in output.delivery_phases),
                    "structured_data": {"phases": output.delivery_phases, "weeks": output.total_estimated_weeks},
                },
                {
                    "artifact_type": ArtifactType.RESOURCE_ESTIMATES.value,
                    "title": "Resource Estimates",
                    "content_markdown": "# Resources\n\n" + "\n".join(
                        f"- {k}: {v}" for k, v in output.resource_roles.items()
                    ),
                    "structured_data": output.resource_roles,
                },
            ],
        )
