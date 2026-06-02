# Sprint 4A — Specialist Implementation Agents (Design)

**Status:** Design only — no implementation in this sprint  
**Prerequisite:** Discovery gate **APPROVED FOR SPRINT 4** ([DISCOVERY_GATE_FINAL_REPORT.md](./DISCOVERY_GATE_FINAL_REPORT.md))  
**Related:** [PHASE2_DESIGN.md](./PHASE2_DESIGN.md), [AGENT_EVALUATION_FRAMEWORK.md](./AGENT_EVALUATION_FRAMEWORK.md), [PROMPT_ARCHITECTURE.md](./PROMPT_ARCHITECTURE.md) (if present), discovery prompts v1.2–1.3

---

## 1. Executive summary

Sprint 4A extends the **approved discovery pipeline** (Planner → Business Analyst → System Architect) with three **implementation-focused specialist agents** that run **in parallel** after architecture is complete:

| Agent | Role |
|-------|------|
| **Backend Lead** | API contracts, services, domain model, persistence, migrations, backend delivery plan |
| **Frontend Lead** | IA, flows, components, client state, API consumption, frontend delivery plan |
| **QA Lead** | Test matrices, functional/integration/security/performance strategy, QA delivery plan |

The design **reuses** Phase 2 infrastructure unchanged: `ConsultationExecutionEngine`, job queue, LangGraph checkpointer, SSE, `LLMUsageModel` + `CostCalculator`, `PromptLoader` / `PromptRenderer`, and `LLMAgent` validation flow.

**New surface area only:**

- Graph version `v2-phase2-implementation`
- Expanded Pydantic schemas + prompt templates v1.1 (strict JSON)
- Specialist artifact builders (replacing stub artifact passthrough in `LLMAgent`)
- Programmatic quality + gate scoring for specialists
- Package manifest sections for implementation artifacts

**Explicitly frozen (no changes in 4A):** Planner, Business Analyst, Architect agents/prompts/schemas; queue; checkpointing; SSE; cost tracking pipeline; prompt loader/renderer architecture.

---

## 2. Scope and constraints

### 2.1 In scope

| Item | Deliverable in implementation sprint (4B) |
|------|-------------------------------------------|
| Pydantic v2 schemas | `backend_lead.py`, `frontend_lead.py`, `qa_lead.py` (breaking expand) |
| Prompts | `backend_v1.1`, `frontend_v1.1`, `qa_v1.1` with STRICT JSON MODE |
| Artifact builders | `builders_implementation.py` or extend `builders.py` |
| Graph | `build_phase2_implementation_graph()` |
| Engine routing | `GRAPH_VERSION_IMPLEMENTATION`, execution seeding, upstream context |
| Validation | `quality.py` + `openai_scoring.py` extensions |
| Gate script | `run_implementation_validation_gate.py` (pilot scenarios) |
| DB enum | Additive `artifact_type` values (Alembic 004) |

### 2.2 Out of scope (Sprint 4A / deferred)

- Project Manager, CTO Review (Phase 2 full graph — unchanged)
- Code generation, repo scaffolding, actual migrations
- Changes to discovery agent prompts or schemas
- New LLM providers, billing caps, PDF export
- Replacing sequential `parallel_specialists` handler (keep existing pattern)

---

## 3. Workflow update

### 3.1 Current vs target

```
DISCOVERY (frozen)     IMPLEMENTATION (new graph version)
─────────────────     ─────────────────────────────────
ingest                  ingest
  → planner               → planner
  → business_analyst      → business_analyst
  → system_architect      → system_architect
  → finalize_discovery      → parallel_specialists  ← BE, FE, QA (reuse handler)
                              → join_specialists
                              → finalize_implementation
```

**No edge** from discovery-only finalizer to specialists: implementation runs use a **dedicated graph** and `finalize_implementation` node (clone of `finalize_discovery` with expanded package sections).

### 3.2 LangGraph definition (proposed)

New file: `backend/app/agents/graph/phase2_implementation_graph.py`

```python
# Pseudocode — mirrors phase2_discovery_graph + parallel block from phase2_graph.py
ingest → planner → business_analyst → system_architect
       → parallel_specialists  # BACKEND_LEAD, FRONTEND_LEAD, QA_LEAD
       → join_specialists
       → finalize_implementation → END
```

| Constant | Value |
|----------|--------|
| `GRAPH_VERSION_IMPLEMENTATION` | `v2-phase2-implementation` |
| `PHASE2_IMPLEMENTATION_AGENT_SEQUENCE` | Planner, BA, Architect, BE, FE, QA (sequence_order 1–6) |
| `PHASE2_IMPLEMENTATION_PARALLEL_AGENTS` | Same as `PHASE2_PARALLEL_AGENTS` today |

**Checkpointing:** Same `thread_id = run_id`; parallel node merges state updates via existing `_run_agent_node` loop in `execution_engine.py` (no graph topology change to checkpoint/SSE).

### 3.3 Run configuration

| Setting | Discovery runs | Implementation runs |
|---------|----------------|---------------------|
| `GRAPH_VERSION` env / run config | `v2-phase2-discovery` | `v2-phase2-implementation` |
| Default for new projects (4B) | TBD — recommend **implementation** as default post-4B | |
| `AGENT_EXECUTION_MODE` | `llm` | `llm` |

Existing discovery runs and tests remain on `v2-phase2-discovery`.

### 3.4 Upstream context contract

Specialists receive `AgentContext.upstream_outputs` populated from graph state (unchanged mechanism). **4B enhancement** (design requirement): inject **artifact-shaped summaries** where JSON blobs are large:

| Jinja variable | Source state key | Used by |
|----------------|------------------|---------|
| `planner` | `planner_output` | BE, FE, QA |
| `business_analyst` | `ba_output` | BE, FE, QA |
| `system_architect` | `architect_output` | BE, FE, QA |
| `database_design` | `architect_output.database_schema_description` + infra hints | **Backend only** |
| `user_stories` | `ba_output.user_stories` | FE, QA (optional dedicated block) |

Prompt templates must list **exact** upstream fields; renderer already supports `_UPSTREAM_KEYS` — add `database_design` filter in 4B without changing loader architecture.

---

## 4. Agent contracts

### 4.1 Backend Lead

**Purpose:** Turn discovery outputs into an implementation-ready backend plan.

| Direction | Contract |
|-----------|----------|
| **Inputs** | BRD (`ba_output`), user stories, architecture (`architect_output`), database design |
| **Output schema** | `BackendLeadOutput` v2 (see §5.1) |
| **Artifacts (6)** | See §6.1 |
| **Parallelism** | Runs with FE/QA; must not assume UI implementation |
| **Criticality** | Non-critical for `RunStatus` (same as today — failure → `PARTIAL`, not `FAILED`) |

**Traceability rules (prompt-enforced):**

- Every `high` / `critical` user story → ≥1 API endpoint
- Every architect `services[]` → entry in `service_boundaries` or `service_design`
- `migration_plan` tables ⊆ entities in `domain_models`

### 4.2 Frontend Lead

**Purpose:** Define client application structure consumable by engineering without redesigning APIs.

| Direction | Contract |
|-----------|----------|
| **Inputs** | BRD, user stories, architecture (incl. `tech_stack.frontend`) |
| **Output schema** | `FrontendLeadOutput` v2 (see §5.2) |
| **Artifacts (6)** | See §6.2 |
| **Parallelism** | Must not define REST paths (reference BE artifact themes only) |

**Traceability rules:**

- Each `high` priority story → screen in `page_inventory` or step in `user_flows`
- `api_consumption_plan` entries reference logical endpoint groups (not invent paths contradicting BE)

### 4.3 QA Lead

**Purpose:** Risk-based test planning aligned to BRD, stories, and architecture NFRs.

| Direction | Contract |
|-----------|----------|
| **Inputs** | BRD, user stories, architecture (security, scalability) |
| **Output schema** | `QALeadOutput` v2 (see §5.3) |
| **Artifacts (6)** | See §6.3 |

**Traceability rules:**

- `acceptance_test_matrix` rows reference `US-xxx` ids
- ≥1 security test case when SOC2/HIPAA/GDPR/PCI appears in NFRs
- Performance strategy references architect/planner latency or uptime NFRs when present

---

## 5. Pydantic schemas (v2 — design)

Current v1 schemas are **minimal stubs** (`backend_lead.py`, `frontend_lead.py`, `qa_lead.py`). v2 expands to match Sprint 4A outputs while keeping **single JSON root per agent** (LLM returns one object; builders fan out to artifacts).

### 5.1 `BackendLeadOutput` v2

```python
class ApiEndpoint(BaseModel):
    method: str  # GET|POST|PUT|PATCH|DELETE
    path: str
    description: str
    auth_required: bool = True
    idempotent: bool = False
    related_story_ids: list[str] = Field(default_factory=list)

class DomainEntity(BaseModel):
    name: str
    description: str
    key_attributes: list[str] = Field(default_factory=list)
    relationships: list[str] = Field(default_factory=list)

class RepositoryModule(BaseModel):
    path: str  # e.g. app/domain/orders
    responsibility: str
    owns_entities: list[str] = Field(default_factory=list)

class MigrationStep(BaseModel):
    order: int
    name: str
    description: str
    tables_affected: list[str] = Field(default_factory=list)

class DeliveryPhase(BaseModel):
    name: str
    goals: list[str]
    duration_weeks: int

class BackendLeadOutput(BaseModel):
    api_summary: str
    endpoints: list[ApiEndpoint]  # min 5 for medium+ complexity
    service_design: list[dict]  # [{name, responsibility, interfaces}] aligned to architect
    domain_models: list[DomainEntity]  # min 3
    repository_structure: list[RepositoryModule]
    migration_plan: list[MigrationStep]  # min 2 steps
    authentication_strategy: str
    data_flow_summary: str
    backend_roadmap: list[DeliveryPhase]  # min 2 phases
```

**Validation minimums (L2):** `len(endpoints) >= 5`, `len(domain_models) >= 3`, `len(migration_plan) >= 2`, `api_summary` length ≥ 80.

### 5.2 `FrontendLeadOutput` v2

```python
class PageInventoryItem(BaseModel):
    id: str
    name: str
    route: str
    primary_role: str
    related_story_ids: list[str] = Field(default_factory=list)

class UserFlow(BaseModel):
    id: str
    name: str
    steps: list[str]  # ordered
    entry_screen_id: str
    related_story_ids: list[str] = Field(default_factory=list)

class ApiConsumptionItem(BaseModel):
    screen_or_flow_id: str
    endpoints_used: list[str]  # logical groups or /v1/... paths from BE
    caching_notes: str = ""

class ComponentNode(BaseModel):
    name: str
    parent: str | None = None
    responsibility: str

class FrontendLeadOutput(BaseModel):
    ux_principles: str
    design_system_notes: str
    page_inventory: list[PageInventoryItem]  # min 5
    user_flows: list[UserFlow]  # min 3
    component_hierarchy: list[ComponentNode]  # min 5
    state_management_strategy: str
    api_consumption_plan: list[ApiConsumptionItem]
    frontend_roadmap: list[DeliveryPhase]
```

**Backward compatibility:** Deprecate flat `screens: list[ScreenNode]` in favor of `page_inventory` (migration maps `screens` → `page_inventory` in stub only).

### 5.3 `QALeadOutput` v2

```python
class AcceptanceMatrixRow(BaseModel):
    story_id: str
    criterion: str
    test_level: str  # unit|integration|e2e
    priority: str

class TestCase(BaseModel):
    id: str
    title: str
    category: str  # functional|integration|security|performance
    steps: list[str]
    expected_result: str
    related_story_ids: list[str] = Field(default_factory=list)

class PerformanceTestStrategy(BaseModel):
    summary: str
    targets: list[str]  # e.g. p95 < 300ms
    tools: list[str] = Field(default_factory=list)

class QALeadOutput(BaseModel):
    test_strategy_summary: str
    acceptance_test_matrix: list[AcceptanceMatrixRow]  # min rows = # stories
    functional_test_cases: list[TestCase]
    integration_test_cases: list[TestCase]
    security_test_cases: list[TestCase]
    performance_test_strategy: PerformanceTestStrategy
    qa_roadmap: list[DeliveryPhase]
    risks: list[RiskItem] = Field(default_factory=list)  # retained from v1
```

**Validation minimums:** ≥5 functional cases, ≥3 integration, ≥2 security (when regulated NFRs), matrix covers all story ids.

---

## 6. Artifact builders

Today `LLMAgent` uses `DISCOVERY_LLM_AGENTS` for real builders; specialists validate JSON then **still attach stub artifacts** (lines 77–80 in `llm_agent.py`). Sprint 4B must add `IMPLEMENTATION_LLM_AGENTS` and builder functions.

### 6.1 Backend Lead → artifacts

| User-facing output | `ArtifactType` | Builder source field |
|--------------------|----------------|----------------------|
| API Specification | `api_spec` (exists) | `endpoints`, `api_summary` |
| Service Design | `service_design` (exists) | `service_design` |
| Domain Models | **`domain_model`** (new enum) | `domain_models` |
| Repository Structure | **`repository_structure`** (new) | `repository_structure` |
| Database Migration Plan | **`database_migration_plan`** (new) | `migration_plan` |
| Backend Delivery Roadmap | **`backend_roadmap`** (new) | `backend_roadmap` |

Retain `backend_architecture` as optional composite markdown (auth + data flow) for backward-compatible API consumers.

### 6.2 Frontend Lead → artifacts

| User-facing output | `ArtifactType` | Builder source field |
|--------------------|----------------|----------------------|
| Page Inventory | **`page_inventory`** (new) or `frontend_spec` | `page_inventory` |
| User Flow Mapping | **`user_flow_map`** (new) | `user_flows` |
| Component Hierarchy | `component_architecture` (exists) | `component_hierarchy` |
| State Management Strategy | **`state_management_plan`** (new) | `state_management_strategy` |
| API Consumption Plan | **`api_consumption_plan`** (new) | `api_consumption_plan` |
| Frontend Delivery Roadmap | **`frontend_roadmap`** (new) | `frontend_roadmap` |

Deprecate single monolithic `frontend_design` as primary; optional summary artifact for package TOC.

### 6.3 QA Lead → artifacts

| User-facing output | `ArtifactType` | Builder source field |
|--------------------|----------------|----------------------|
| Acceptance Test Matrix | **`acceptance_test_matrix`** (new) | `acceptance_test_matrix` |
| Functional Test Cases | `test_cases` (exists) | `functional_test_cases` |
| Integration Test Cases | **`integration_test_cases`** (new) | `integration_test_cases` |
| Security Test Cases | **`security_test_cases`** (new) | `security_test_cases` |
| Performance Test Strategy | **`performance_test_strategy`** (new) | `performance_test_strategy` |
| QA Delivery Roadmap | **`qa_roadmap`** (new) | `qa_roadmap` |

Retain `test_strategy` as executive summary artifact; `risk_matrix` from `risks`.

### 6.4 Implementation package manifest

New constant `IMPLEMENTATION_PACKAGE_SECTIONS` (engine):

```python
IMPLEMENTATION_PACKAGE_SECTIONS = [
    # Discovery (unchanged)
    ArtifactType.CONSULTATION_PLAN,
    ArtifactType.BRD,
    ArtifactType.ARCHITECTURE_DOC,
    ArtifactType.DATABASE_SCHEMA,
    ArtifactType.USER_STORIES,
    # Backend
    ArtifactType.API_SPEC,
    ArtifactType.SERVICE_DESIGN,
    ArtifactType.DOMAIN_MODEL,
    ArtifactType.REPOSITORY_STRUCTURE,
    ArtifactType.DATABASE_MIGRATION_PLAN,
    ArtifactType.BACKEND_ROADMAP,
    # Frontend
    ArtifactType.PAGE_INVENTORY,
    ArtifactType.USER_FLOW_MAP,
    ArtifactType.COMPONENT_ARCHITECTURE,
    ArtifactType.STATE_MANAGEMENT_PLAN,
    ArtifactType.API_CONSUMPTION_PLAN,
    ArtifactType.FRONTEND_ROADMAP,
    # QA
    ArtifactType.ACCEPTANCE_TEST_MATRIX,
    ArtifactType.TEST_CASES,
    ArtifactType.INTEGRATION_TEST_CASES,
    ArtifactType.SECURITY_TEST_CASES,
    ArtifactType.PERFORMANCE_TEST_STRATEGY,
    ArtifactType.QA_ROADMAP,
]
```

`finalize_implementation` calls `_build_consultation_package(run_id, GRAPH_VERSION_IMPLEMENTATION)` with missing-section reporting identical to discovery.

---

## 7. Prompt templates (v1.1 design)

Follow discovery pattern (`planner_v1` v1.2+):

1. **STRICT JSON MODE** block (no markdown, exact field names)
2. **FORBIDDEN FIELD NAMES** table (v1 aliases → v2)
3. **EXACT JSON STRUCTURE** with nested required keys
4. **Quality targets** table (minimum counts per gate rubric)
5. System prompt sections use `###` headings only — `##` reserved for `## System Prompt` and `## User Prompt Template` boundaries (loader truncation lesson from Sprint 3.7)

### 7.1 Template IDs

| Agent | Current | Sprint 4B target |
|-------|---------|------------------|
| Backend Lead | `backend_v1` v1.0.0 | `backend_v1` v1.1.0 |
| Frontend Lead | `frontend_v1` v1.0.0 | `frontend_v1` v1.1.0 |
| QA Lead | `qa_v1` v1.0.0 | `qa_v1` v1.1.0 |

`manifest.yaml` defaults unchanged (same template_id, bump version in frontmatter).

### 7.2 User prompt inputs (per agent)

**Backend** — add after architect block:

```jinja
## Database design (from System Architect)
{{ database_design }}

## User stories (reference for endpoint traceability)
{{ business_analyst | default('') }}
```

**Frontend** — emphasize `tech_stack` and stories.

**QA** — emphasize NFRs and `acceptance_criteria_global`.

### 7.3 `LLMAgent` integration (4B code change)

```python
IMPLEMENTATION_LLM_AGENTS = frozenset({
    AgentType.BACKEND_LEAD,
    AgentType.FRONTEND_LEAD,
    AgentType.QA_LEAD,
})

# In execute():
if self.agent_type in DISCOVERY_LLM_AGENTS | IMPLEMENTATION_LLM_AGENTS:
    artifacts = build_artifacts_for_agent(...)
else:
    ...
```

Remove stub artifact passthrough for implementation agents.

---

## 8. Validation strategy

### 8.1 Layer model (extends AGENT_EVALUATION_FRAMEWORK)

| Layer | Discovery (frozen) | Implementation (new) |
|-------|--------------------|----------------------|
| L1 Schema | Pydantic in `LLMAgent` | Same — v2 models |
| L2 Programmatic | `evaluate_*_output` | Add `evaluate_backend_output`, `evaluate_frontend_output`, `evaluate_qa_output` |
| L3 Artifact | Required artifact types present | `IMPLEMENTATION_PACKAGE_SECTIONS` subset checks |
| L4 Human | Manual review doc | Per-release sampling |
| L5 Gate | `run_openai_validation_gate.py` | `run_implementation_validation_gate.py` |

### 8.2 Programmatic checks (sketch)

**Backend (`evaluate_backend_output`)**

- Endpoint count vs story count
- Each endpoint has `method` + `path` matching `^/[a-z0-9_/-]+$`
- `domain_models` non-empty; `migration_plan` ordered by `order`
- Architect service names appear in `service_design`

**Frontend (`evaluate_frontend_output`)**

- `page_inventory` routes unique
- `user_flows` reference valid `entry_screen_id`
- No `/v1/` path invention in FE JSON (regex guard)

**QA (`evaluate_qa_output`)**

- Matrix story_ids ⊆ BA story ids
- Case IDs unique; categories valid enum
- Security cases required when NFR blob matches `soc2|hipaa|gdpr|pci`

### 8.3 Gate pass criteria (pilot)

Mirror discovery gate thresholds:

| Agent | Composite score | Per-scenario floor |
|-------|-----------------|------------------|
| Backend Lead | ≥ 4.0 avg | ≥ 4.0 each pilot scenario |
| Frontend Lead | ≥ 4.0 avg | ≥ 4.0 |
| QA Lead | ≥ 4.0 avg | ≥ 4.0 |
| Schema validation | 100% | All 6 agents |
| Artifacts | 100% | All required implementation artifact types |
| Cost tracking | tokens > 0, provider = openai | 6 agents |
| Checkpoint recovery | PASS | After parallel block |

**Pilot scenarios:** Reuse `food_delivery`, `hospital_mgmt`, `crm_saas` on `GRAPH_VERSION_IMPLEMENTATION`.

### 8.4 Scoring functions (new in `openai_scoring.py`)

| Agent | Categories (1–5) |
|-------|------------------|
| Backend | `api_coverage`, `service_alignment`, `domain_model_quality`, `migration_quality`, `roadmap_quality` |
| Frontend | `journey_coverage`, `flow_clarity`, `component_structure`, `state_strategy`, `api_consumption` |
| QA | `matrix_traceability`, `functional_cases`, `integration_cases`, `security_cases`, `performance_strategy` |

Reuse `keyword_relevance(product_idea, output, domain_keywords)` from scenario metadata.

---

## 9. Evaluation metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Story → API coverage | 100% high/critical stories | Backend L2 + gate |
| Story → screen coverage | 100% high/critical | Frontend L2 |
| Story → matrix row | 100% story ids | QA L2 |
| Architect alignment | No orphan services | Backend service_design check |
| JSON validity | 100% | L1 |
| Avg specialist score | ≥ 4.0 | Gate (pilot n=3) |
| Package completeness | 100% sections | L3 manifest |
| Regression discovery | Unchanged scores on `v2-phase2-discovery` | CI split by graph_version |

**Non-goals for automated scoring:** Code compileability, OpenAPI lint, Playwright feasibility.

---

## 10. Cost impact

### 10.1 Baseline (discovery only — measured)

From [MANUAL_REVIEW_CIVIL_ESTIMATION.md](./MANUAL_REVIEW_CIVIL_ESTIMATION.md) (`gpt-4o-mini`):

| Agent | Tokens | Cost USD |
|-------|--------|----------|
| Planner | 1,859 | $0.000442 |
| BA | 3,128 | $0.000987 |
| Architect | 3,054 | $0.000674 |
| **Discovery total** | **8,041** | **$0.002103** |

Discovery gate pilot (3 scenarios): **~22,178 tokens**, **~$0.0058** total (~7.4k tokens/run).

### 10.2 Specialist increment (estimate)

Specialist prompts include **full upstream JSON** (planner + BA + architect). Observed architect prompt ~2,500 tokens; expect specialist **input** ~2,000–3,500 tokens each.

| Agent | Est. prompt | Est. completion | Est. total | Est. cost (gpt-4o-mini) |
|-------|-------------|-----------------|------------|-------------------------|
| Backend Lead | 3,200 | 900 | 4,100 | $0.0010 |
| Frontend Lead | 2,800 | 800 | 3,600 | $0.0009 |
| QA Lead | 2,900 | 1,100 | 4,000 | $0.0011 |

**Parallel wall-clock:** ~max(BE, FE, QA) LLM latency, not sum (engine already sequential-invokes parallel node in-process; provider concurrency may serialize).

### 10.3 Full implementation run (per project)

| Phase | Tokens (est.) | Cost USD (est.) |
|-------|---------------|-----------------|
| Discovery (6 agents) | 8,000–12,000 | $0.002–$0.004 |
| Specialists (3) | 10,000–14,000 | $0.003–$0.004 |
| **Total** | **18,000–26,000** | **$0.005–$0.008** |

**3-pilot gate run (implementation graph):** ~54k–78k tokens, **~$0.015–$0.024** (3× single run).

### 10.4 Cost tracking (unchanged mechanism)

Each specialist execution already creates `LLMUsageModel` rows via `UsageService` in `_run_agent_node`. No schema changes to cost tables.

**4B verification:** Confirm `agent_type` ∈ `{backend_lead, frontend_lead, qa_lead}` rows appear with non-zero tokens when `IMPLEMENTATION_LLM_AGENTS` enabled.

### 10.5 Operational notes

- `max_output_tokens` default 4096 may be tight for QA v2 — recommend **6144** for `qa_lead` in run config profile (not global architecture change).
- Rate limits: 3 parallel calls after 3 sequential discovery calls → burst of 3; size worker pool accordingly.

---

## 11. Migration strategy

### 11.1 Phased delivery (recommended)

| Phase | Work | Risk |
|-------|------|------|
| **4B-1** | Schemas + prompts + builders + `IMPLEMENTATION_LLM_AGENTS` | Medium — JSON drift |
| **4B-2** | Graph + engine routing + package sections + Alembic enums | Low |
| **4B-3** | Quality + scoring + gate script + CI tests | Low |
| **4B-4** | Pilot gate on 3 scenarios; manual review template | Low |

### 11.2 Database (Alembic 004 — additive only)

```sql
ALTER TYPE artifact_type ADD VALUE IF NOT EXISTS 'domain_model';
ALTER TYPE artifact_type ADD VALUE IF NOT EXISTS 'repository_structure';
-- ... (all new values from §6)
```

No changes to `run_jobs`, `llm_usage`, `run_events`, checkpointer tables.

### 11.3 Enum / constants (Python)

| File | Change |
|------|--------|
| `domain/enums.py` | `GRAPH_VERSION_IMPLEMENTATION`, new `ArtifactType` members, `PHASE2_IMPLEMENTATION_AGENT_SEQUENCE` |
| `repositories.py` | Seed 6 executions for implementation sequence |
| `execution_engine.py` | Route graph builder; `finalize_implementation`; package sections |
| `llm_agent.py` | `IMPLEMENTATION_LLM_AGENTS` + builders |
| `artifacts/builders.py` | Specialist builder functions |
| `manifest.yaml` | Bump template versions only |

### 11.4 Backward compatibility

| Consumer | Behavior |
|----------|----------|
| API `graph_version=v2-phase2-discovery` | Unchanged 3-agent package |
| API `graph_version=v2-phase2-implementation` | Full discovery + specialist package |
| Stub mode | Stub agents updated to emit v2-shaped JSON + artifacts for CI without API keys |
| Existing artifacts | Old runs retain v1 artifact shapes; no retroactive migration |

### 11.5 Testing strategy

| Test | Purpose |
|------|---------|
| `test_implementation_pipeline.py` | E2E stub + optional `@pytest.mark.llm` |
| `test_prompt_loader.py` | Specialist templates include STRICT JSON + schema field names |
| `test_implementation_quality.py` | L2 evaluators |
| Discovery regression | `test_discovery_pipeline.py` unchanged on discovery graph_version |

### 11.6 Rollout

1. Deploy with `GRAPH_VERSION` default still `v2-phase2-discovery`.
2. Enable implementation graph via feature flag / project setting.
3. Run implementation gate on staging OpenAI key.
4. Flip default after gate PASS (same bar as Sprint 3.8).

---

## 12. Architecture reuse map

| Component | Action in 4B |
|-----------|--------------|
| `ConsultationExecutionEngine` | Add graph branch + finalize handler only |
| `parallel_specialists` handler | **Reuse as-is** |
| `JobRepository` / queue | **No change** |
| `get_checkpointer()` | **No change** |
| SSE `_publish` | **No change** (more `agent_started` events) |
| `UsageService` + `CostCalculator` | **No change** |
| `PromptLoader` / `PromptRenderer` | New template content only |
| `LLMAgent` | Expand agent frozenset + builders |
| Discovery prompts/schemas | **Frozen** |

---

## 13. Risks and mitigations

| Risk | Mitigation |
|------|------------|
| v2 schema too large for model JSON | Strict min counts, not max; QA `max_output_tokens` bump |
| BE/FE API drift | FE `api_consumption_plan` references BE paths from same run state |
| Stub/LLM artifact mismatch | Single builder path for both modes in 4B |
| Package section explosion | Group artifacts in API TOC by agent |
| Gate cost increase | Pilot-only env flag `IMPLEMENTATION_GATE_PILOT_ONLY=1` |
| Loader truncation regression | Use `###` for subsections in specialist prompts |

---

## 14. Implementation checklist (Sprint 4B)

- [ ] `BackendLeadOutput` / `FrontendLeadOutput` / `QALeadOutput` v2
- [ ] Prompt templates v1.1.0 (STRICT JSON)
- [ ] `build_backend_artifacts`, `build_frontend_artifacts`, `build_qa_artifacts`
- [ ] `IMPLEMENTATION_LLM_AGENTS` in `llm_agent.py`
- [ ] `phase2_implementation_graph.py` + engine wiring
- [ ] `GRAPH_VERSION_IMPLEMENTATION` seeding in `RunRepository`
- [ ] Alembic 004 artifact enums
- [ ] `evaluate_*` + `score_*_categories` + gate script
- [ ] Docs: `IMPLEMENTATION_GATE_REPORT.md` after pilot

---

## 15. References

| Document | Relevance |
|----------|-----------|
| [DISCOVERY_GATE_FINAL_REPORT.md](./DISCOVERY_GATE_FINAL_REPORT.md) | Gate passed — unlocks 4A |
| [BA_QUALITY_ANALYSIS.md](./BA_QUALITY_ANALYSIS.md) | Prompt quality patterns to copy |
| [PHASE2_DESIGN.md](./PHASE2_DESIGN.md) | Parallel specialist precedent |
| `backend/app/agents/graph/phase2_graph.py` | Parallel block reference |
| `backend/app/agents/implementations/llm_agent.py` | Current specialist gap (stub artifacts) |
| `prompt_templates/backend_v1.md` | v1.0.0 baseline |

---

*Sprint 4A — design complete. Implementation deferred to Sprint 4B per project plan.*
