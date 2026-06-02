"""
CONSULTAI Stub Agent Implementations
====================================
Purpose: Phase 1 placeholder agents returning schema-valid sample outputs.
Why it exists: Enables end-to-end testing without LLM API keys (ADR-0009).
Dependencies: BaseAgent, output schemas.
Future extension: Replace with LLMAgent subclasses using LangChain chat models.
"""

from app.agents.interfaces.base_agent import AgentContext, AgentResult, BaseAgent
from app.agents.schemas.business_analyst import BusinessAnalystOutput, UserStory
from app.agents.schemas.cto_review import CTOReviewOutput, ReviewIssue
from app.agents.schemas.system_architect import ServiceDefinition, SystemArchitectOutput
from app.domain.enums import AgentType, ArtifactType


class StubBusinessAnalystAgent(BaseAgent[BusinessAnalystOutput]):
    agent_type = AgentType.BUSINESS_ANALYST
    output_schema = BusinessAnalystOutput

    def execute(self, context: AgentContext) -> AgentResult:
        output = BusinessAnalystOutput(
            brd_summary=f"[STUB] Business requirements for: {context.title}",
            functional_requirements=[
                "User registration and authentication",
                "Browse restaurants and menus",
                "Place and track orders",
            ],
            non_functional_requirements=[
                "99.9% availability target",
                "API p95 latency under 300ms",
                "PCI-DSS considerations for payments",
            ],
            stakeholder_requirements=[
                "Students: fast ordering on campus",
                "Restaurants: order management dashboard",
                "Operations: delivery tracking",
            ],
            user_stories=[
                UserStory(
                    id="US-001",
                    title="Place order",
                    description="As a student I want to order food so I can receive delivery on campus.",
                    acceptance_criteria=["Order confirmation within 2 minutes", "Payment authorized"],
                ),
                UserStory(
                    id="US-002",
                    title="Track delivery",
                    description="As a student I want live tracking so I know when food arrives.",
                    acceptance_criteria=["Status updates within 30 seconds", "ETA displayed"],
                ),
                UserStory(
                    id="US-003",
                    title="Split payment",
                    description="As a student I want to split a bill with roommates.",
                    acceptance_criteria=["Each payer charged correct share", "Order blocked if split fails"],
                ),
            ],
        )
        data = output.model_dump()
        return AgentResult(
            agent_type=self.agent_type,
            output=data,
            token_usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            artifacts=[
                {
                    "artifact_type": ArtifactType.BRD.value,
                    "title": "Business Requirements Document",
                    "content_markdown": f"# BRD\n\n{output.brd_summary}",
                    "structured_data": data,
                },
                {
                    "artifact_type": ArtifactType.USER_STORIES.value,
                    "title": "User Story Backlog",
                    "content_markdown": "# User Stories\n\n" + "\n".join(
                        f"- **{s.id}**: {s.title}" for s in output.user_stories
                    ),
                    "structured_data": {"user_stories": [s.model_dump() for s in output.user_stories]},
                },
            ],
        )


class StubSystemArchitectAgent(BaseAgent[SystemArchitectOutput]):
    agent_type = AgentType.SYSTEM_ARCHITECT
    output_schema = SystemArchitectOutput

    def execute(self, context: AgentContext) -> AgentResult:
        ba = context.upstream_outputs.get("business_analyst", {})
        output = SystemArchitectOutput(
            architecture_overview=f"[STUB] Microservices-oriented architecture for {context.title}",
            tech_stack={
                "frontend": "Next.js / TypeScript",
                "backend": "FastAPI / Python",
                "database": "PostgreSQL",
                "cache": "Redis",
            },
            scalability_plan="Horizontally scale API and worker services; read replicas for PostgreSQL.",
            database_schema_description="Users, orders, restaurants, deliveries — normalized relational schema.",
            services=[
                ServiceDefinition(
                    name="order-service",
                    responsibility="Order lifecycle and payments integration",
                    interfaces=["REST", "events"],
                )
            ],
            security_considerations=[
                "JWT access tokens with short TTL",
                "Encrypt data in transit (TLS) and sensitive fields at rest",
                "Role-based access control on admin surfaces",
            ],
            infrastructure_recommendations=["Docker Compose dev", "Kubernetes production", "CDN for static assets"],
        )
        data = output.model_dump()
        return AgentResult(
            agent_type=self.agent_type,
            output=data,
            token_usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            artifacts=[
                {
                    "artifact_type": ArtifactType.ARCHITECTURE_DOC.value,
                    "title": "Architecture Document",
                    "content_markdown": f"# Architecture\n\n{output.architecture_overview}",
                    "structured_data": data,
                },
                {
                    "artifact_type": ArtifactType.DATABASE_SCHEMA.value,
                    "title": "Database Schema",
                    "content_markdown": f"## Schema\n\n{output.database_schema_description}",
                    "structured_data": {"description": output.database_schema_description},
                },
                {
                    "artifact_type": ArtifactType.INFRASTRUCTURE_PLAN.value,
                    "title": "Infrastructure Plan",
                    "content_markdown": "# Infrastructure\n\n"
                    + "\n".join(f"- {r}" for r in output.infrastructure_recommendations),
                    "structured_data": {"recommendations": output.infrastructure_recommendations},
                },
            ],
        )


class StubCTOReviewAgent(BaseAgent[CTOReviewOutput]):
    agent_type = AgentType.CTO_REVIEW
    output_schema = CTOReviewOutput

    def execute(self, context: AgentContext) -> AgentResult:
        output = CTOReviewOutput(
            review_summary=f"[STUB] CTO review completed for {context.title}",
            contradictions=[],
            missing_requirements=[
                ReviewIssue(
                    category="security",
                    description="Payment flow threat model not specified",
                    severity="medium",
                    affected_agents=["business_analyst"],
                )
            ],
            recommendations=[
                "Add observability (OpenTelemetry) before MVP launch",
                "Define SLIs for order placement latency",
            ],
            risk_assessment="Medium risk — stub phase; full LLM review pending Phase 2.",
            overall_readiness="approved_with_conditions",
        )
        data = output.model_dump()
        return AgentResult(
            agent_type=self.agent_type,
            output=data,
            token_usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            artifacts=[
                {
                    "artifact_type": ArtifactType.CTO_REVIEW.value,
                    "title": "CTO Final Review",
                    "content_markdown": f"# CTO Review\n\n{output.review_summary}",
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
            ],
        )
