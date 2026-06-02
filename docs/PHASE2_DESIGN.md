# CONSULTAI Phase 2 — Multi-Agent Consulting Platform Design

**Status:** Implemented  
**Prerequisite:** Phase 1.5 complete and approved as foundation  
**Related:** [AGENT_WORKFLOW_V2.md](./AGENT_WORKFLOW_V2.md), [AGENT_DESIGN.md](./AGENT_DESIGN.md), [LLM_PROVIDER_ARCHITECTURE.md](./LLM_PROVIDER_ARCHITECTURE.md), [COST_ANALYTICS.md](./COST_ANALYTICS.md), [COST_TRACKING_DESIGN.md](./COST_TRACKING_DESIGN.md)

---

## 1. Executive summary

Phase 2 transforms CONSULTAI from a **3-agent stub workflow** into a **production-grade, 8-agent consulting pipeline** that simulates an elite software consulting team. A new **Planner Agent** becomes the orchestration entry point; downstream agents consume a **shared context package**. Real LLM calls run through a **thin provider abstraction**; cost, checkpointing, retry, and job durability from Phase 1.5 are **reused unchanged**.

| Principle | Phase 2 application |
|-----------|---------------------|
| Extend, don’t rewrite | New `phase2_graph.py`; `graph_version` selects graph; Phase 1 runs unchanged |
| One agent contract | Keep `BaseAgent` + `AgentContext`; add `LLMAgent` implementation |
| One execution engine | Extend `ConsultationExecutionEngine` handlers map; no second orchestrator |
| One cost pipeline | Extend `UsageService` + `llm_usage`; no parallel billing tables |
| Minimal new tables | Enum extensions + optional `consultation_packages`; artifacts already versioned |

**Gate:** Implementation starts only after this document and companion specs are reviewed and approved.

---

## 2. Phase 2 objective

Deliver an end-to-end consultation that transforms a raw product idea into an **implementation-ready project package** containing ten validated artifacts (see §8). Users observe live progress via existing SSE; operators see per-agent token/cost data; failed agents retry with backoff; crashed workers reclaim jobs and resume from LangGraph checkpoints.

**Explicitly out of scope for Phase 2:**

- Stripe billing / hard budget caps (Phase 3 hooks only)
- PDF/ZIP export pipelines (Phase 3)
- Chroma RAG over past projects (Phase 3)
- Kubernetes / multi-region deployment
- Human-in-the-loop approval gates (future)

---

## 3. Phase 2 architecture review

### 3.1 Foundation inventory (Phase 1.5 — do not replace)

| Component | Role in Phase 2 |
|-----------|-----------------|
| PostgreSQL `run_jobs` | Unchanged job queue |
| `JobRepository` | Claim, DLQ, visibility reclaim, retry reset |
| `run_events` + Redis pub/sub | SSE replay + live stream |
| LangGraph checkpointer | Resume mid-graph; critical for parallel branch |
| `ConsultationExecutionEngine` | Single orchestrator; add Phase 2 graph + agents |
| `llm_usage` + `UsageService` | Real token/cost rows from LLM adapters |
| `AgentArtifactModel.version` | Per-artifact versioning on upsert |
| Cancel / retry API | Unchanged semantics |

### 3.2 Architectural conflicts — none blocking

| Potential conflict | Resolution |
|--------------------|------------|
| Phase 1 linear graph vs Phase 2 parallel | Separate `build_phase2_graph()`; `graph_version` routes at engine startup |
| `AgentType` enum already has BE/FE/QA/PM but unused | Activate in Phase 2; add `planner` only new enum value |
| `ConsultationState` partial Phase 2 fields | Add `planner_output`; rename `architect_output` key stays for compat |
| Stub vs LLM mode | `AGENT_EXECUTION_MODE=stub|llm` — same graph, different agent factory |
| Unique `(run_id, agent_type)` on executions | Satisfied — 8 distinct agent types per run |

### 3.3 Complexity budget — rejected patterns

| Rejected | Why | Alternative |
|----------|-----|-------------|
| Second orchestration service | Duplicates worker/engine | Extend existing engine |
| Per-agent microservices | Ops burden | Monolithic worker + LangGraph |
| Agent Framework / AutoGen parallel stack | Two mental models | LangGraph only |
| Separate “prompt service” | Over-abstraction | `prompts/{agent}.yaml` + Jinja |
| Event-sourced artifacts | Migration cost | Upsert `agent_artifacts` with `version++` |
| Dynamic graph from Planner | Unbounded complexity | Planner outputs **metadata**; graph topology is static v2 |

### 3.4 Migration risks

| Risk | Severity | Mitigation |
|------|----------|------------|
| PostgreSQL `agent_type` enum add `planner` | Low | Alembic `ALTER TYPE ... ADD VALUE` |
| PostgreSQL `artifact_type` enum additions | Low | Additive enum values only |
| Longer runs → worker occupancy | Medium | Tune visibility timeout; horizontal workers |
| LLM rate limits | Medium | Per-agent retry + backoff; optional run config throttle |
| Cost underestimation | Low | Catalog updates; store raw usage in `metadata` |
| Phase 1 runs after deploy | None | `graph_version=v1-phase1` unchanged |

### 3.5 Performance risks

| Area | Phase 2 impact | Mitigation |
|------|----------------|------------|
| Sequential LLM calls (Planner→BA→Architect) | +latency vs Phase 1 | Accept; parallel block recovers wall-clock |
| Parallel BE/FE/QA (3 concurrent) | 3× peak LLM concurrency per run | Worker pool sizing; provider rate limits |
| Checkpoint writes | More nodes → more writes | Postgres checkpointer already approved |
| SSE events | More agents → more events | Existing `run_events` batching OK |
| Artifact size | Larger markdown payloads | TEXT column; optional S3 in Phase 3 |

**Target:** p95 run completion &lt; 15 minutes for medium complexity (stub &lt; 30s).

### 3.6 Scalability risks

| Bottleneck | Notes |
|------------|-------|
| PG job claim | Same as 1.5; sufficient to ~1k concurrent runs |
| LLM provider quotas | Primary external limit; document per-workspace concurrency cap (Phase 3) |
| Checkpointer table growth | Partition/archive checkpoints older than 90 days (runbook) |

### 3.7 Operational risks

| Risk | Mitigation |
|------|------------|
| Run cost spike | Workspace usage API + dashboard (COST_ANALYTICS.md) |
| Partial package (some agents failed) | `RunStatus.PARTIAL`; package lists missing sections |
| Wrong model configured | Usage row stores actual model; audit in `metadata` |
| Secret leakage in prompts | Never log prompts; redact in `run_events` payloads |

---

## 4. Agent design summary

Eight agents in fixed topology. **Planner is new**; others extend Phase 1 patterns.

| # | Agent | Phase 1 status | Phase 2 change |
|---|-------|----------------|----------------|
| 1 | Planner | — | **New** root agent |
| 2 | Business Analyst | Stub | LLM + richer outputs |
| 3 | System Architect | Stub | LLM + infra plan artifact |
| 4 | Backend Lead | Enum only | **New** implementation |
| 5 | Frontend Lead | Enum only | **New** implementation |
| 6 | QA Lead | Enum only | **New** implementation |
| 7 | Project Manager | Enum only | **New** implementation |
| 8 | CTO Review | Stub | LLM cross-artifact review |

Full per-agent specification: [AGENT_DESIGN.md](./AGENT_DESIGN.md).

### 4.1 Shared standards (all agents)

| Requirement | Implementation |
|-------------|----------------|
| Prompt template | `backend/app/agents/prompts/{agent_type}.md` |
| Structured output | Pydantic `*Output` in `agents/schemas/` |
| Cost tracking | Engine calls `UsageService.record_usage()` after each agent |
| Retry | Engine `_run_agent_node` backoff (existing 1.5) |
| Checkpoint | LangGraph node boundary (automatic) |
| Metrics | `execution_time_ms`, tokens in `llm_usage`; optional Prometheus later |
| Validation | `BaseAgent.validate_output()` before persist |

### 4.2 Planner as orchestration entry

Planner does **not** dynamically rewrite the graph. It produces:

- `project_classification` (type, domain, audience)
- `complexity_assessment` (tier, drivers, estimated effort band)
- `domain_analysis`
- `consultation_plan` (ordered objectives, constraints)
- `shared_context` (dict consumed by all downstream agents via `AgentContext.upstream_outputs["planner"]`)
- `missing_information` (questions user could answer in Phase 3)
- `planning_metadata` (model hints, risk flags, recommended depth)

Downstream agents **must** read `shared_context`; engine injects it in `_build_agent_context()`.

---

## 5. Workflow design summary

```
Planner → Business Analyst → System Architect
    → [Parallel] Backend Lead | Frontend Lead | QA Lead
    → Project Manager → CTO Review → Finalize Package
```

Detailed node spec: [AGENT_WORKFLOW_V2.md](./AGENT_WORKFLOW_V2.md).

### 5.1 Graph versioning

| `graph_version` | Graph builder | `phase` |
|-----------------|---------------|---------|
| `v1-phase1` | `build_phase1_graph` | 1 |
| `v2-phase2-full` | `build_phase2_graph` | 2 |

`RunService.start_run()` sets version from `settings.graph_version` (default `v2-phase2-full` after Phase 2 deploy).

### 5.2 Parallel execution strategy

Use LangGraph **fan-out / fan-in** (single parallel supervisor node or three edges into a join node):

```mermaid
flowchart LR
    ARCH[System Architect] --> PAR{parallel_join}
    PAR --> BE[Backend Lead]
    PAR --> FE[Frontend Lead]
    PAR --> QA[QA Lead]
    BE --> JOIN[join_specialists]
    FE --> JOIN
    QA --> JOIN
    JOIN --> PM[Project Manager]
```

**Join rule:** PM node runs only when all three specialists are `completed` or `failed` (partial state allowed; PM documents gaps).

### 5.3 Failure handling (inherits 1.5)

| Failure | Behavior |
|---------|----------|
| Transient LLM error | Agent retry with exponential backoff |
| Validation error | Agent `failed`; graph continues if engine policy allows partial |
| All retries exhausted | Execution `failed`; run → `PARTIAL` or `FAILED` |
| Worker crash | Job reclaimed; checkpoint resume |
| User cancel | Cooperative stop between nodes |
| DLQ | Job `dead_letter` after max attempts |

---

## 6. LLM provider architecture summary

Single **`LLMClient` protocol** with three adapters (OpenAI, Anthropic, Google Gemini). Configuration-driven selection. Details: [LLM_PROVIDER_ARCHITECTURE.md](./LLM_PROVIDER_ARCHITECTURE.md).

```mermaid
flowchart TB
    Agent[LLMAgent.execute] --> Client[LLMClient.complete]
    Client --> OpenAI[OpenAIAdapter]
    Client --> Anthropic[AnthropicAdapter]
    Client --> Gemini[GeminiAdapter]
    Client --> Usage[UsageRecord]
    Usage --> UsageSvc[UsageService]
```

**No** per-agent provider classes — agents receive `LLMClient` via factory.

---

## 7. Database changes

### 7.1 Enum extensions (Alembic `003_phase2_agents`)

**`agent_type` — add:**

```
planner
```

(Other Phase 2 types already exist in schema from Phase 1 forward-compatibility.)

**`artifact_type` — add:**

| Value | Agent |
|-------|-------|
| `consultation_plan` | Planner |
| `shared_context` | Planner |
| `infrastructure_plan` | Architect |
| `backend_architecture` | Backend Lead |
| `frontend_design` | Frontend Lead |
| `screen_hierarchy` | Frontend Lead |
| `component_architecture` | Frontend Lead |
| `test_plan` | QA Lead |
| `risk_matrix` | QA Lead |
| `test_cases` | QA Lead |
| `delivery_timeline` | PM |
| `resource_estimates` | PM |
| `cto_risk_assessment` | CTO |
| `final_recommendations` | CTO |
| `consultation_package` | Finalize node |

Existing types (`brd`, `api_spec`, etc.) remain mapped to same agents.

### 7.2 `consultation_runs` — no structural change

- `graph_version` default → `v2-phase2-full`
- `phase` default → `2` for new runs
- `config` JSONB gains optional: `llm_provider`, `llm_model`, `temperature`, `max_tokens`

### 7.3 `agent_executions` — seed 8 rows

`RunRepository._seed_executions()` branches on `graph_version`:

| sequence_order | agent_type |
|----------------|------------|
| 1 | planner |
| 2 | business_analyst |
| 3 | system_architect |
| 4–6 | backend_lead, frontend_lead, qa_lead (parallel group) |
| 7 | project_manager |
| 8 | cto_review |

### 7.4 Optional: `consultation_packages` (recommended)

Denormalized package index for fast download API:

| Column | Type |
|--------|------|
| `id` | UUID PK |
| `run_id` | UUID FK UNIQUE |
| `version` | INT |
| `manifest` | JSONB (artifact_id → type, title, version) |
| `checksum` | VARCHAR |
| `created_at` | TIMESTAMPTZ |

**Alternative (simpler):** assemble package from `agent_artifacts` query at read time — start with this; add table if query cost matters.

### 7.5 Artifact versioning (existing)

On upsert `(execution_id, artifact_type)`:

- If content changed → `version += 1`
- Store `checksum` (SHA-256 of markdown)
- Retry re-run increments version only when output differs

### 7.6 LangGraph checkpoint schema

No change — continues using `langgraph` schema from 1.5.

### 7.7 `llm_usage` — no schema change

Phase 2 populates real tokens. Optional index addition:

```sql
CREATE INDEX idx_llm_usage_model ON llm_usage (workspace_id, model_name, created_at DESC);
```

---

## 8. Output package

### 8.1 Required deliverables (10 sections)

| # | Section | Primary artifact_type | Agent |
|---|---------|----------------------|-------|
| 1 | Consultation Plan | `consultation_plan` | Planner |
| 2 | BRD | `brd` | Business Analyst |
| 3 | User Stories | `user_stories` | Business Analyst |
| 4 | Architecture Design | `architecture_doc` | System Architect |
| 5 | Database Design | `database_schema` | System Architect |
| 6 | API Specification | `api_spec` | Backend Lead |
| 7 | Frontend Design | `frontend_design` | Frontend Lead |
| 8 | QA Strategy | `test_strategy` | QA Lead |
| 9 | Sprint Plan | `sprint_plan` | Project Manager |
| 10 | CTO Review | `cto_review` | CTO Review |

**Bundle:** `consultation_package` JSON manifest + optional combined markdown in `finalize` node.

### 8.2 Persistence rules

- All outputs → `agent_artifacts` with Pydantic-validated `structured_data` + `content_markdown`
- All outputs schema-validated before INSERT
- Recoverable via `GET /runs/{id}/artifacts` (new) and per-type filter
- Versioned via existing `version` column

---

## 9. API changes

### 9.1 Modified endpoints

| Endpoint | Change |
|----------|--------|
| `POST /projects/{id}/runs` | Seeds 8 executions; default `graph_version=v2-phase2-full`; accepts `config.llm_*` |
| `GET /runs/{id}` | Returns 8 executions; includes `package_ready` boolean |
| `GET /runs/{id}/stream` | New event types: `planner_completed`, `parallel_started`, `parallel_completed` |

### 9.2 New endpoints (additive)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/runs/{id}/artifacts` | List all artifacts with type, version, title |
| GET | `/runs/{id}/artifacts/{type}` | Latest artifact by type |
| GET | `/runs/{id}/package` | Assembled consultation package manifest + links |
| GET | `/workspaces/{id}/usage/by-model` | Cost/token grouped by model (see COST_ANALYTICS) |
| GET | `/workspaces/{id}/usage/by-agent` | Cost/token grouped by agent_type |

### 9.3 Unchanged

Auth, workspaces, projects, cancel, retry, usage run/workspace endpoints.

---

## 10. Cost impact analysis

### 10.1 Estimated tokens per run (medium app)

| Agent | Est. input | Est. output | Notes |
|-------|------------|-------------|-------|
| Planner | 2k | 1.5k | Full idea + classification |
| Business Analyst | 8k | 4k | Includes planner context |
| System Architect | 10k | 5k | BA + planner |
| Backend Lead | 12k | 4k | Parallel; architect + BA refs |
| Frontend Lead | 12k | 4k | Parallel |
| QA Lead | 10k | 3k | Parallel |
| Project Manager | 15k | 3k | All upstream summaries |
| CTO Review | 20k | 5k | Cross-artifact review |
| **Total** | **~89k** | **~29.5k** | **~118k tokens/run** |

### 10.2 Estimated cost (GPT-4o catalog)

| Metric | Estimate |
|--------|----------|
| Input @ $2.50/1M | ~$0.22 |
| Output @ $10/1M | ~$0.30 |
| **Per run** | **~$0.50–$1.50** (complexity dependent) |

Gemini Flash: ~$0.05–$0.15/run (recommended default for dev/staging).

### 10.3 Workspace economics

| Runs/month | GPT-4o | Gemini Flash |
|------------|--------|--------------|
| 100 | $50–$150 | $5–$15 |
| 1,000 | $500–$1,500 | $50–$150 |

Phase 2 delivers **visibility** via existing `llm_usage`; billing enforcement is Phase 3.

Details: [COST_ANALYTICS.md](./COST_ANALYTICS.md).

---

## 11. Migration plan

### 11.1 Sprint order (recommended)

| Sprint | Deliverable | Depends on |
|--------|-------------|------------|
| **S1** | Enums, schemas, prompts (stub), `phase2_graph`, seed 8 executions | — |
| **S2** | `LLMClient` + adapters + `LLMAgent` base | S1 |
| **S3** | Planner + BA + Architect LLM agents | S2 |
| **S4** | Parallel BE/FE/QA + join + PM | S3 |
| **S5** | CTO review + finalize package + artifacts API | S4 |
| **S6** | Cost analytics endpoints + dashboard | S2 |
| **S7** | Integration tests, load test stub, docs/ADR 0019+ | S5 |

### 11.2 Deployment steps

1. Deploy migration `003_phase2_agents` (enums only — no downtime).
2. Deploy API/worker with `GRAPH_VERSION=v1-phase1` default (canary).
3. Flip `GRAPH_VERSION=v2-phase2-full` for new runs.
4. Set `AGENT_EXECUTION_MODE=llm` in staging; validate costs.
5. Production: default provider `google` / `gemini-2.0-flash`; premium workspaces opt into OpenAI.

### 11.3 Rollback

| Action | Effect |
|--------|--------|
| Revert `GRAPH_VERSION` env | New runs use Phase 1 graph |
| `AGENT_EXECUTION_MODE=stub` | Zero LLM cost; full pipeline structure testable |
| Prior runs | Unaffected — immutable `graph_version` on row |

### 11.4 Backfill

No backfill required. Optional: re-run failed Phase 1 runs via `POST /runs/{id}/retry` if product allows.

---

## 12. Implementation file map (preview)

| Area | New / modified files |
|------|---------------------|
| Graph | `agents/graph/phase2_graph.py` |
| Agents | `agents/implementations/llm_*.py`, `agents/implementations/stub_*.py` (extend) |
| LLM | `infrastructure/llm/client.py`, `openai_adapter.py`, `anthropic_adapter.py`, `gemini_adapter.py`, `factory.py` |
| Prompts | `agents/prompts/*.md` |
| Schemas | `agents/schemas/planner.py`, extend existing |
| Engine | `execution_engine.py` — graph router, planner context, parallel handlers |
| Enums | `domain/enums.py` — `PLANNER`, `PHASE2_AGENT_SEQUENCE` |
| API | `api/v1/artifacts.py`, extend `runs.py` |
| Migrations | `003_phase2_agents.py` |
| Tests | `test_phase2_graph.py`, `test_llm_adapters.py`, `test_package.py` |
| ADRs | `0019-planner-agent`, `0020-phase2-graph`, `0021-llm-provider-layer` |

---

## 13. Success criteria (Phase 2 complete)

- [ ] Planner runs first; all agents consume `shared_context`
- [ ] Full 8-agent graph executes (stub and LLM modes)
- [ ] Parallel BE/FE/QA completes with join before PM
- [ ] All 10 package sections persisted and schema-validated
- [ ] `GET /runs/{id}/package` returns recoverable manifest
- [ ] LLM usage recorded per agent with correct provider/model
- [ ] Workspace cost analytics API functional
- [ ] Phase 1.5 job/SSE/cancel/checkpoint behavior preserved
- [ ] ADRs 0019+ and Developer Guide updated
- [ ] No dual orchestrators; no Redis job queue reintroduction

---

## 14. Approval checklist

| Reviewer question | Answer |
|-------------------|--------|
| Does this rewrite Phase 1.5? | **No** — extends engine, graph, enums, agents |
| Is Planner dynamic orchestration? | **No** — static graph; dynamic **context** only |
| Are abstractions minimal? | **Yes** — one `LLMClient`, one `LLMAgent` pattern |
| Can we ship stub-only first? | **Yes** — S1 delivers full topology without LLM cost |

**Approve Phase 2 implementation:** _______________ Date: _______________

---

*Companion documents contain executable-level detail. Do not begin coding until approval is recorded.*
