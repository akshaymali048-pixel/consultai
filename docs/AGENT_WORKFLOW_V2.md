# CONSULTAI Agent Workflow v2

**Version:** `v2-phase2-full`  
**Status:** Proposed  
**Parent:** [PHASE2_DESIGN.md](./PHASE2_DESIGN.md)

---

## 1. Overview

Workflow v2 implements an eight-agent consulting pipeline with one **parallel execution block** after system architecture. The graph is **static**; the Planner Agent influences behavior through **shared context**, not dynamic topology.

```mermaid
flowchart TB
    INGEST[ingest] --> PLAN[planner]
    PLAN --> BA[business_analyst]
    BA --> ARCH[system_architect]
    ARCH --> PAR[parallel_specialists]
    PAR --> BE[backend_lead]
    PAR --> FE[frontend_lead]
    PAR --> QA[qa_lead]
    BE --> JOIN[join_specialists]
    FE --> JOIN
    QA --> JOIN
    JOIN --> PM[project_manager]
    PM --> CTO[cto_review]
    CTO --> FIN[finalize_package]
    FIN --> END_NODE[END]
```

---

## 2. LangGraph nodes

| Node name | Handler | LangGraph type | Notes |
|-----------|---------|----------------|-------|
| `ingest` | `_ingest_node` | Sequential | Load project; init state; publish `run_started` |
| `planner` | `_run_agent_node(PLANNER)` | Sequential | **Entry agent** — produces shared context |
| `business_analyst` | `_run_agent_node(BA)` | Sequential | Requires `planner_output` |
| `system_architect` | `_run_agent_node(ARCHITECT)` | Sequential | Requires BA output |
| `parallel_specialists` | `_fan_out_specialists` | Fan-out | Schedules BE, FE, QA |
| `backend_lead` | `_run_agent_node(BE)` | Parallel branch | Independent execution row |
| `frontend_lead` | `_run_agent_node(FE)` | Parallel branch | Independent execution row |
| `qa_lead` | `_run_agent_node(QA)` | Parallel branch | Independent execution row |
| `join_specialists` | `_join_specialists` | Fan-in | Waits for all three; merges state |
| `project_manager` | `_run_agent_node(PM)` | Sequential | Requires join |
| `cto_review` | `_run_agent_node(CTO)` | Sequential | Cross-artifact review |
| `finalize_package` | `_finalize_package_node` | Sequential | Build manifest; set run status |
| `END` | — | Terminal | — |

---

## 3. State model (`ConsultationState`)

### 3.1 Core fields (unchanged)

| Field | Set by | Purpose |
|-------|--------|---------|
| `run_id`, `project_id`, `workspace_id` | ingest | Identity |
| `product_idea`, `title` | ingest | Raw input |
| `phase`, `graph_version` | ingest | Routing metadata |
| `errors` | any node | Partial failure collection |
| `current_agent` | each agent node | SSE / debugging |
| `messages` | optional | LangGraph message history (future tool calls) |

### 3.2 Agent output fields

| State key | Agent | Required before |
|-----------|-------|-----------------|
| `planner_output` | Planner | BA |
| `ba_output` | Business Analyst | Architect |
| `architect_output` | System Architect | Parallel block |
| `backend_output` | Backend Lead | Join |
| `frontend_output` | Frontend Lead | Join |
| `qa_output` | QA Lead | Join |
| `pm_output` | Project Manager | CTO |
| `cto_output` | CTO Review | Finalize |

### 3.3 State transitions

```mermaid
stateDiagram-v2
    [*] --> ingest
    ingest --> planner: project loaded
    planner --> business_analyst: shared_context set
    business_analyst --> system_architect: ba_output valid
    system_architect --> parallel_specialists: architect_output valid
    parallel_specialists --> backend_lead: fan-out
    parallel_specialists --> frontend_lead: fan-out
    parallel_specialists --> qa_lead: fan-out
    backend_lead --> join_specialists: done or failed
    frontend_lead --> join_specialists: done or failed
    qa_lead --> join_specialists: done or failed
    join_specialists --> project_manager: all branches settled
    project_manager --> cto_review: pm_output valid
    cto_review --> finalize_package: cto_output valid
    finalize_package --> [*]: package persisted
```

**Partial transition rule:** If a specialist `failed`, join still proceeds; `errors[]` records agent; PM/CTO address gaps in output.

---

## 4. Node inputs and outputs

### 4.1 ingest

| Input | Output state update |
|-------|---------------------|
| DB: project, run | `product_idea`, `title`, ids, empty outputs |

**Events:** `run_started`

---

### 4.2 planner

| Input | Output |
|-------|--------|
| `product_idea`, `title` | `planner_output` |
| | Artifacts: `consultation_plan`, `shared_context` |

**Downstream contract:** `AgentContext.upstream_outputs["planner"]` = full `planner_output`.

**Events:** `agent_started`, `agent_chunk` (optional), `agent_completed`

---

### 4.3 business_analyst

| Input | Output |
|-------|--------|
| `planner_output.shared_context` | `ba_output` |
| `product_idea` | Artifacts: `brd`, `user_stories` |

---

### 4.4 system_architect

| Input | Output |
|-------|--------|
| `planner_output`, `ba_output` | `architect_output` |
| | Artifacts: `architecture_doc`, `database_schema`, `infrastructure_plan` |

---

### 4.5 Parallel specialists (backend_lead, frontend_lead, qa_lead)

| Input | Output |
|-------|--------|
| `planner_output`, `ba_output`, `architect_output` | respective `*_output` |
| | BE: `api_spec`, `service_design`, `backend_architecture` |
| | FE: `frontend_design`, `screen_hierarchy`, `component_architecture` |
| | QA: `test_strategy`, `test_plan`, `risk_matrix`, `test_cases` |

**Parallelism:** Three separate LangGraph branches OR `asyncio.gather` inside `parallel_specialists` node (implementation choice — prefer **native LangGraph parallel** for checkpoint granularity per branch).

**Events:** `parallel_started`, per-agent events, `parallel_completed`

---

### 4.6 project_manager

| Input | Output |
|-------|--------|
| All upstream outputs (summarized in prompt) | `pm_output` |
| | Artifacts: `sprint_plan`, `delivery_timeline`, `resource_estimates` |

---

### 4.7 cto_review

| Input | Output |
|-------|--------|
| Artifact summaries / structured refs from all agents | `cto_output` |
| | Artifacts: `cto_review`, `cto_risk_assessment`, `final_recommendations` |

---

### 4.8 finalize_package

| Input | Output |
|-------|--------|
| All artifacts for run | `consultation_package` artifact |
| | Run status → `completed` or `partial` |

**Events:** `run_completed` or `run_failed`

---

## 5. Retry paths

### 5.1 Per-agent retry (in-node)

Handled by `ConsultationExecutionEngine._run_agent_node` (Phase 1.5):

```
attempt 1 → LLM call
  → transient error? → sleep(backoff) → attempt 2
  → validation error? → no retry (configurable: 1 retry on validation)
  → max_retries exceeded → execution status FAILED
```

| Error class | Retry? | Backoff |
|-------------|--------|---------|
| HTTP 429, 503 | Yes | 2s, 4s, 8s |
| Timeout | Yes | 2s, 4s, 8s |
| 401, 400 (bad key/prompt) | No | — |
| Pydantic validation | No* | — |
| Cancel requested | No | Stop between attempts |

\*Optional single retry with “fix JSON” prompt in Phase 2.1.

### 5.2 Graph-level resume

| Scenario | Behavior |
|----------|----------|
| Worker crash mid-node | Job reclaimed; `compiled.invoke(None, config)` resumes checkpoint |
| Failed specialist, rest OK | Join → PM → CTO with `errors` |
| User `POST /retry` | Reset job; clear checkpoints for thread OR resume from failed node (config: `retry_from_scratch=true` default) |

### 5.3 Parallel branch retry

Each specialist retries **independently**. One failed branch does not restart siblings.

---

## 6. Failure handling

| Failure mode | Run status | Package |
|--------------|------------|---------|
| Planner fails | `FAILED` | Empty |
| BA fails after planner | `FAILED` or `PARTIAL` | Plan only |
| Architect fails | `PARTIAL` | Plan + BA |
| One specialist fails | `PARTIAL` | Missing BE/FE/QA sections |
| PM fails | `PARTIAL` | Upstream only |
| CTO fails | `PARTIAL` | All except CTO section |
| Cancel mid-run | `CANCELLED` | Whatever completed |
| DLQ (job) | `FAILED` | Same as last checkpoint |

**Engine policy:** `FAILED` if planner or BA fails; `PARTIAL` if later agents fail (configurable via `settings.strict_completion`).

---

## 7. Checkpoint strategy

### 7.1 Checkpointer

- **Dev/test:** `MemorySaver` (SQLite tests)
- **Production:** `PostgresSaver` (Phase 1.5)

**Thread ID:** `str(run_id)` — unchanged.

### 7.2 Checkpoint boundaries

Checkpoint after **every node** (LangGraph default). Critical for:

- Long CTO review node
- Parallel branches (each specialist node independent)

### 7.3 Resume semantics

```python
config = {"configurable": {"thread_id": str(run_id)}}
state = compiled.get_state(config)
if state and state.next:
    compiled.invoke(None, config=config)  # resume
```

**Parallel resume:** LangGraph restarts incomplete branches only.

### 7.4 Cancel + checkpoint

Cancel flag checked **before** each `_run_agent_node`. If set:

- Do not invoke next node
- Run → `CANCELLED`
- Checkpoint preserved for audit (no delete)

---

## 8. Execution seeding (DB)

On `start_run` with `v2-phase2-full`:

| sequence_order | agent_type | langgraph_node |
|----------------|------------|----------------|
| 1 | planner | planner |
| 2 | business_analyst | business_analyst |
| 3 | system_architect | system_architect |
| 4 | backend_lead | backend_lead |
| 5 | frontend_lead | frontend_lead |
| 6 | qa_lead | qa_lead |
| 7 | project_manager | project_manager |
| 8 | cto_review | cto_review |

Parallel agents share sequence band 4–6; ordering for display only.

---

## 9. SSE event catalog (v2 additions)

| Event | Payload highlights |
|-------|-------------------|
| `planner_completed` | `classification`, `complexity` |
| `parallel_started` | `agents: [backend_lead, frontend_lead, qa_lead]` |
| `parallel_completed` | `succeeded`, `failed` counts |
| `package_ready` | `artifact_count`, `missing_sections[]` |

All Phase 1.5 events remain (`agent_started`, `agent_completed`, `agent_chunk`, etc.).

---

## 10. Comparison: v1 vs v2

| Aspect | v1-phase1 | v2-phase2-full |
|--------|-----------|----------------|
| Agents | 3 | 8 |
| Entry | ingest → BA | ingest → **Planner** → BA |
| Parallel | No | BE, FE, QA |
| PM / specialists | No | Yes |
| Package | Ad-hoc artifacts | `consultation_package` manifest |
| Typical duration (stub) | &lt;5s | &lt;30s |
| Typical duration (LLM) | N/A | 5–15 min |

---

*Implementation: `backend/app/agents/graph/phase2_graph.py` + engine router. ADR-0020 (to be created at build time).*
