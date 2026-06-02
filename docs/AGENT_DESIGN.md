# CONSULTAI Agent Design — Phase 2

**Status:** Proposed  
**Parent:** [PHASE2_DESIGN.md](./PHASE2_DESIGN.md), [AGENT_WORKFLOW_V2.md](./AGENT_WORKFLOW_V2.md)

---

## 1. Agent implementation pattern

All agents implement the same structural pattern:

```
agents/
├── interfaces/base_agent.py      # AgentContext, AgentResult, BaseAgent
├── implementations/
│   ├── llm_agent.py              # LLMAgent base (Phase 2)
│   ├── stub_agents.py            # Stub* (dev/CI)
│   └── llm/                      # llm_planner.py, llm_ba.py, ...
├── schemas/                      # Pydantic output models
├── prompts/                      # (future) PromptLoader reads ../prompt_templates/
└── registry.py                   # get_agent(type, mode) → BaseAgent
```

| Layer | Responsibility |
|-------|----------------|
| **Prompt** | Instructions + output JSON schema excerpt |
| **LLMAgent** | Render prompt → `LLMClient.complete` → validate → artifacts |
| **Engine** | Retry, cancel, usage, DB, SSE |
| **Schema** | Single source of truth for validation + API docs |

---

## 2. Agent index

| Agent | `AgentType` | Sequence | Parallel? |
|-------|-------------|----------|-----------|
| [Planner](#3-planner-agent) | `planner` | 1 | No |
| [Business Analyst](#4-business-analyst-agent) | `business_analyst` | 2 | No |
| [System Architect](#5-system-architect-agent) | `system_architect` | 3 | No |
| [Backend Lead](#6-backend-lead-agent) | `backend_lead` | 4 | **Yes** |
| [Frontend Lead](#7-frontend-lead-agent) | `frontend_lead` | 5 | **Yes** |
| [QA Lead](#8-qa-lead-agent) | `qa_lead` | 6 | **Yes** |
| [Project Manager](#9-project-manager-agent) | `project_manager` | 7 | No |
| [CTO Review](#10-cto-review-agent) | `cto_review` | 8 | No |

---

## 3. Planner Agent

### Purpose

First agent in the pipeline. Transforms a raw product idea into a structured consultation plan and **shared context** that constrains and guides all downstream agents. Acts as the **orchestration entry point** for context (not graph topology).

### Inputs

| Source | Fields |
|--------|--------|
| `AgentContext` | `product_idea`, `title`, `config` |
| Upstream | None |

### Outputs

| Artifact type | Content |
|---------------|---------|
| `consultation_plan` | Objectives, phases, deliverables list |
| `shared_context` | Domain vocabulary, constraints, assumptions, NFR hints |

**Pydantic schema:** `PlannerOutput`

```python
class PlannerOutput(BaseModel):
    project_classification: ProjectClassification
    complexity_assessment: ComplexityAssessment
    domain_analysis: DomainAnalysis
    consultation_plan: ConsultationPlan
    shared_context: SharedContextPackage
    missing_information: list[str]
    planning_metadata: dict
```

### Dependencies

| Dependency | Why |
|------------|-----|
| `LLMClient` | Classification and planning |
| `prompts/planner.md` | System instructions |
| None upstream | Root agent |

### Failure modes

| Mode | Impact | Mitigation |
|------|--------|------------|
| LLM timeout | Run cannot proceed | Retry; fail run if exhausted |
| Vague product idea | Low-quality plan | `missing_information` surfaced in UI |
| Over-long output | Token cost spike | `max_output_tokens` cap |
| Invalid JSON | Validation fail | Single structured-output retry |

### Retry strategy

Standard engine backoff (3 attempts). No partial publish — planner must complete.

### Cost implications

| Profile | Est. tokens | Est. cost (Gemini Flash) |
|---------|-------------|--------------------------|
| Typical | ~3.5k total | &lt;$0.01 |
| GPT-4o | ~3.5k total | ~$0.02 |

Lowest relative cost in pipeline; **do not skip** — downstream quality depends on shared context.

### Extension points

- User Q&A loop to fill `missing_information` (Phase 3)
- RAG over similar past projects (Chroma)
- Industry-specific planner prompt variants via `config.planner_profile`

---

## 4. Business Analyst Agent

### Purpose

Produce business requirements, user stories, and acceptance criteria from the product idea **guided by the Planner's shared context**.

### Inputs

| Source | Fields |
|--------|--------|
| `product_idea`, `title` | Raw idea |
| `upstream_outputs["planner"]` | `shared_context`, `consultation_plan`, classification |

### Outputs

| Artifact type | Content |
|---------------|---------|
| `brd` | Business Requirements Document (markdown) |
| `user_stories` | Backlog with acceptance criteria (structured JSON) |

**Schema:** `BusinessAnalystOutput` (extends Phase 1 fields)

### Dependencies

| Dependency | Why |
|------------|-----|
| Planner output | Required |
| `prompts/business_analyst.md` | BA role |

### Failure modes

| Mode | Impact | Mitigation |
|------|--------|------------|
| Planner context missing | Engine rejects before invoke | Guard in engine |
| Incomplete BRD | Partial package | CTO flags in review |
| Story format invalid | Validation error | Retry with format reminder |

### Retry strategy

3× backoff on transient errors. Validation: 0 retries (default).

### Cost implications

| Profile | Est. tokens | Est. cost (GPT-4o) |
|---------|-------------|-------------------|
| Typical | ~12k | ~$0.08 |

Second-largest input context growth (planner + idea).

### Extension points

- Export to Jira/Linear (Phase 3)
- Custom BRD templates per workspace

---

## 5. System Architect Agent

### Purpose

Design system architecture, database model, and infrastructure plan based on BA requirements and planner constraints.

### Inputs

| Source | Fields |
|--------|--------|
| Planner | `shared_context`, complexity, domain |
| BA | `ba_output`, BRD summary, user stories |

### Outputs

| Artifact type | Content |
|---------------|---------|
| `architecture_doc` | C4-style narrative, components, integrations |
| `database_schema` | Tables, relationships (structured) |
| `infrastructure_plan` | Cloud topology, scaling, observability |

**Schema:** `SystemArchitectOutput`

### Dependencies

Planner + BA outputs (engine builds summarized context to control tokens).

### Failure modes

| Mode | Impact | Mitigation |
|------|--------|------------|
| Contradictory requirements | Hallucinated architecture | CTO review catches |
| Token overflow | Truncated design | Summarize BA input in engine |
| Incompatible stack choices | Downstream BE/FE confusion | `shared_context.tech_constraints` |

### Retry strategy

Standard 3× backoff.

### Cost implications

| Profile | Est. tokens | Est. cost (GPT-4o) |
|---------|-------------|-------------------|
| Typical | ~15k | ~$0.10 |

### Extension points

- Diagram generation (Mermaid) in `structured_data`
- Terraform skeleton export (Phase 3)

---

## 6. Backend Lead Agent

### Purpose

Define API specification, service boundaries, authentication approach, and backend service design aligned with architecture.

### Inputs

| Source | Fields |
|--------|--------|
| Planner | `shared_context` |
| BA | Functional requirements, stories |
| Architect | `architecture_doc`, `database_schema`, `infrastructure_plan` |

### Outputs

| Artifact type | Content |
|---------------|---------|
| `api_spec` | OpenAPI-style endpoints, models |
| `service_design` | Service boundaries, responsibilities |
| `backend_architecture` | Auth strategy, data flows |

**Schema:** `BackendLeadOutput`

### Dependencies

Runs **in parallel** with Frontend and QA leads after Architect.

### Failure modes

| Mode | Impact | Mitigation |
|------|--------|------------|
| API/DB mismatch | Integration defects | CTO cross-check |
| Auth underspec | Security risk | QA security test cases |
| Branch timeout | Missing API spec | PM notes gap; partial package |

### Retry strategy

Independent per branch — 3× backoff each.

### Cost implications

| Profile | Est. tokens | Est. cost (GPT-4o) |
|---------|-------------|-------------------|
| Typical | ~16k | ~$0.11 |

Runs parallel — wall-clock not additive, **cost is additive**.

### Extension points

- OpenAPI YAML export file
- gRPC / GraphQL variants via config

---

## 7. Frontend Lead Agent

### Purpose

Design user flows, UI architecture, screen hierarchy, and component structure consistent with BA stories and architect constraints.

### Inputs

| Source | Fields |
|--------|--------|
| Planner | `shared_context`, UX hints |
| BA | User stories, acceptance criteria |
| Architect | System boundaries, API overview |

### Outputs

| Artifact type | Content |
|---------------|---------|
| `frontend_design` | UX principles, design system notes |
| `screen_hierarchy` | Sitemap / navigation (structured) |
| `component_architecture` | Component tree, state strategy |

**Schema:** `FrontendLeadOutput`

### Dependencies

Parallel with Backend and QA leads.

### Failure modes

| Mode | Impact | Mitigation |
|------|--------|------------|
| API contract drift vs BE | Integration issues | PM + CTO alignment section |
| Over-engineered UI | Scope creep | Planner complexity flag |
| Missing a11y | Quality gap | QA validation scenarios |

### Retry strategy

Independent 3× backoff.

### Cost implications

| Profile | Est. tokens | Est. cost (GPT-4o) |
|---------|-------------|-------------------|
| Typical | ~16k | ~$0.11 |

### Extension points

- Figma prompt export
- Next.js scaffold generation (Phase 3)

---

## 8. QA Lead Agent

### Purpose

Define test strategy, risk matrix, and concrete test cases including edge cases derived from requirements and architecture.

### Inputs

| Source | Fields |
|--------|--------|
| Planner | Risk flags, complexity |
| BA | Stories, acceptance criteria |
| Architect | Components, integrations, NFRs |

### Outputs

| Artifact type | Content |
|---------------|---------|
| `test_strategy` | Levels, tools, coverage goals |
| `risk_matrix` | Severity × likelihood grid |
| `test_cases` | Structured cases with steps |

**Schema:** `QALeadOutput`

### Dependencies

Parallel with Backend and Frontend leads.

### Failure modes

| Mode | Impact | Mitigation |
|------|--------|------------|
| Shallow test cases | Quality risk | CTO review |
| Missing security tests | Vulnerability | Planner NFR → QA prompt |
| Contradicts acceptance criteria | Confusion | Validate against BA schema refs |

### Retry strategy

Independent 3× backoff.

### Cost implications

| Profile | Est. tokens | Est. cost (GPT-4o) |
|---------|-------------|-------------------|
| Typical | ~13k | ~$0.08 |

Often uses **cheaper model** in future routing (Gemini Flash).

### Extension points

- Cypress/Playwright scaffold export
- CI pipeline test stage definition

---

## 9. Project Manager Agent

### Purpose

Synthesize all upstream deliverables into sprint plan, delivery timeline, and resource estimates.

### Inputs

| Source | Fields |
|--------|--------|
| All upstream | Summaries (engine-compressed) |
| Planner | Complexity, classification |
| Parallel outputs | BE, FE, QA status + key artifacts |

**Note:** Engine passes **summaries** not full markdown to control tokens (~15k input budget).

### Outputs

| Artifact type | Content |
|---------------|---------|
| `sprint_plan` | Sprints, milestones, dependencies |
| `delivery_timeline` | Gantt-style phases (structured) |
| `resource_estimates` | Roles, hours, FTE bands |

**Schema:** `ProjectManagerOutput`

### Dependencies

**Requires** `join_specialists` completion.

### Failure modes

| Mode | Impact | Mitigation |
|------|--------|------------|
| Upstream partial | Incomplete plan | Document gaps explicitly |
| Unrealistic estimates | Bad expectations | CTO flags |
| Summary loss | Wrong dependencies | Structured artifact refs in prompt |

### Retry strategy

Standard 3× backoff.

### Cost implications

| Profile | Est. tokens | Est. cost (GPT-4o) |
|---------|-------------|-------------------|
| Typical | ~18k | ~$0.12 |

Large input context — highest input token agent.

### Extension points

- Jira sprint import
- Budget approval workflow

---

## 10. CTO Review Agent

### Purpose

Executive technical review across **all** artifacts: contradictions, missing requirements, risks, and final recommendations.

### Inputs

| Source | Fields |
|--------|--------|
| All agents | Artifact summaries + structured highlights |
| Package manifest draft | Section list |

### Outputs

| Artifact type | Content |
|---------------|---------|
| `cto_review` | Overall assessment (markdown) |
| `cto_risk_assessment` | Prioritized risks |
| `final_recommendations` | Action items, go/no-go hints |

**Schema:** `CTOReviewOutput` (extends Phase 1)

### Dependencies

All prior agents (completed or failed with documented gaps).

### Failure modes

| Mode | Impact | Mitigation |
|------|--------|------------|
| Context overflow | Incomplete review | Engine: top-N risks pre-summary |
| False positive contradictions | Noise | Structured diff inputs |
| LLM "approval bias" | Weak review | Prompt: adversarial stance |

### Retry strategy

Standard 3× backoff. Most expensive node — consider lower temperature (0.1).

### Cost implications

| Profile | Est. tokens | Est. cost (GPT-4o) |
|---------|-------------|-------------------|
| Typical | ~25k | ~$0.18 |

Highest cost agent — candidate for premium model routing.

### Extension points

- Human sign-off gate
- Compliance checklist templates (SOC2, HIPAA)

---

## 11. Cross-agent dependency matrix

```mermaid
flowchart LR
    P[Planner] --> BA[BA]
    P --> ARCH[Architect]
    P --> BE[Backend]
    P --> FE[Frontend]
    P --> QA[QA]
    BA --> ARCH
    BA --> BE
    BA --> FE
    BA --> QA
    ARCH --> BE
    ARCH --> FE
    ARCH --> QA
    BE --> PM[PM]
    FE --> PM
    QA --> PM
    PM --> CTO[CTO]
```

---

## 12. Prompt template standard

Each `prompt_templates/{agent}_v1.md` includes (see [PROMPT_ARCHITECTURE.md](./PROMPT_ARCHITECTURE.md)):

1. Role and seniority persona
2. Input sections (Jinja `{{ shared_context }}`, etc.)
3. Required JSON output schema (embedded or referenced)
4. Quality rules (no hallucinated integrations, mark assumptions)
5. Token discipline (max section length guidance)

**Example variable injection:**

```jinja
## Shared context (from Planner)
{{ planner.shared_context | tojson }}

## Product idea
{{ product_idea }}
```

---

## 13. Validation layer

| Stage | Validator |
|-------|-----------|
| LLM response | JSON parse |
| Structure | Pydantic `*Output` |
| Business rules | Agent-specific `validate_business_rules(output)` optional |
| Artifacts | Each artifact has `ArtifactPayload` sub-model |
| Engine | Reject persist if validation fails |

---

## 14. Metrics collection

| Metric | Storage |
|--------|---------|
| `execution_time_ms` | `llm_usage` |
| Token counts | `llm_usage` |
| `estimated_cost_usd` | `llm_usage` |
| Retry count | `agent_executions.retry_count` |
| Status | `agent_executions.status` |

**Future:** Prometheus counters `consultai_agent_completed_total{agent,status}`.

---

## 15. Stub agent parity

Every `LLMAgent` has a matching `Stub*Agent` that:

- Returns schema-valid fixture data
- Tags `provider=stub`, zero cost
- Runs in CI without API keys

`get_agent(agent_type, mode)` switches implementation.

---

*Per-agent ADRs: 0019 (Planner), 0020 (Graph v2). Implementation must not add agents without updating this document and `AgentType` enum.*
