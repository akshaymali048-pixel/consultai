# CONSULTAI — LLM Cost & Usage Tracking Design

**Status:** Approved for Phase 1.5  
**Goal:** Provider-agnostic usage accounting before Phase 2 real LLM calls  
**Related:** [PHASE1_5_DESIGN.md](./PHASE1_5_DESIGN.md), ADR-0018 (to be created at implementation)

---

## 1. Purpose

Track token usage and estimated cost **per agent invocation**, aggregate to **run** and **workspace**, expose via **API** for dashboards and future billing—without coupling to a single LLM vendor.

Phase 1.5 records **zero-token stub rows** to validate the pipeline; Phase 2 populates real counts from OpenAI, Anthropic, Gemini, etc.

---

## 2. Schema

### 2.1 Table: `llm_usage`

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID PK | Row id |
| `workspace_id` | UUID FK | Tenant for billing |
| `project_id` | UUID FK | Optional context |
| `run_id` | UUID FK | Consultation run |
| `execution_id` | UUID FK | `agent_executions.id` |
| `agent_type` | `agent_type` enum | e.g. `business_analyst` |
| `provider` | VARCHAR(50) | `openai`, `anthropic`, `google`, `stub` |
| `model_name` | VARCHAR(100) | e.g. `gpt-4o`, `gemini-2.0-flash` |
| `prompt_tokens` | INTEGER NOT NULL DEFAULT 0 | Input tokens |
| `completion_tokens` | INTEGER NOT NULL DEFAULT 0 | Output tokens |
| `total_tokens` | INTEGER NOT NULL DEFAULT 0 | Sum or provider-reported total |
| `estimated_cost_usd` | NUMERIC(12, 6) | Computed at write time |
| `execution_time_ms` | INTEGER | Wall clock for agent call |
| `metadata` | JSONB | Raw provider usage blob, request id |
| `created_at` | TIMESTAMPTZ | Event time |

**Indexes:**

- `(run_id)` — run detail
- `(workspace_id, created_at DESC)` — workspace billing period
- `(execution_id)` UNIQUE — one usage row per execution attempt (retries update or insert new row with `attempt` in metadata)

### 2.2 ER diagram

```mermaid
erDiagram
    consultation_runs ||--o{ agent_executions : has
    agent_executions ||--o| llm_usage : records
    workspaces ||--o{ llm_usage : billed_to
    projects ||--o{ llm_usage : optional

    llm_usage {
        uuid id PK
        uuid workspace_id FK
        uuid run_id FK
        uuid execution_id FK
        string provider
        string model_name
        int prompt_tokens
        int completion_tokens
        int total_tokens
        decimal estimated_cost_usd
        int execution_time_ms
    }
```

### 2.3 Sync with `agent_executions.token_usage`

Keep JSONB `token_usage` on execution for debugging; **`llm_usage` is SoT for cost reporting**. Engine writes both on agent complete.

---

## 3. Provider-agnostic design

### 3.1 `UsageRecord` (Pydantic)

```python
class UsageRecord(BaseModel):
    provider: str
    model_name: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    execution_time_ms: int = 0
    metadata: dict = {}
```

### 3.2 `CostCalculator` interface

```python
class CostCalculator(Protocol):
    def estimate_cost_usd(
        self, provider: str, model_name: str,
        prompt_tokens: int, completion_tokens: int,
    ) -> Decimal: ...
```

**Implementation:** `StaticPriceCatalog` — YAML/JSON or DB table `model_pricing` (Phase 1.5: in-code dict; Phase 3: admin UI).

| Provider | Example models | Pricing source |
|----------|----------------|----------------|
| `openai` | gpt-4o, gpt-4o-mini | Per 1M tokens in catalog |
| `anthropic` | claude-3-5-sonnet | Per 1M tokens |
| `google` | gemini-2.0-flash | Per 1M tokens |
| `stub` | `stub-v1` | Always $0 |

### 3.3 Provider adapters (Phase 2)

Each LLM client normalizes response metadata to `UsageRecord`:

- OpenAI: `response.usage`
- Anthropic: `message.usage`
- Google Gemini: `usage_metadata`

Phase 1.5: `StubUsageAdapter` returns zeros with `provider=stub`.

---

## 4. Usage service

### 4.1 `UsageService` responsibilities

| Method | Purpose |
|--------|---------|
| `record_usage(...)` | Insert `llm_usage` after agent completes |
| `get_run_usage(run_id)` | Sum tokens/cost for run |
| `get_workspace_usage(workspace_id, from, to)` | Period aggregate |
| `get_workspace_daily_series(workspace_id, days)` | Dashboard chart |

### 4.2 Write path (execution engine)

```
agent completes
  → build UsageRecord from agent result / LLM response
  → CostCalculator.estimate_cost_usd()
  → UsageService.record_usage()
  → update agent_executions.token_usage
```

### 4.3 Aggregation strategy

| Level | Query |
|-------|--------|
| **Per execution** | `SELECT * FROM llm_usage WHERE execution_id = ?` |
| **Per run** | `SUM(total_tokens), SUM(estimated_cost_usd) ... GROUP BY run_id` |
| **Per workspace** | Filter `workspace_id` + `created_at` range |
| **Per agent type** | `GROUP BY agent_type` for workspace analytics |

**Materialized view (Phase 3):** `workspace_usage_daily` refreshed nightly for large tenants.

Phase 1.5: live SQL aggregates sufficient (&lt;100k rows).

---

## 5. API endpoints

Base: `/v1` — all require auth + workspace access.

| Method | Path | Description |
|--------|------|-------------|
| GET | `/runs/{id}/usage` | Run totals + per-agent breakdown |
| GET | `/workspaces/{id}/usage` | Query `?from=&to=` period summary |
| GET | `/workspaces/{id}/usage/daily` | Query `?days=30` time series |
| GET | `/executions/{id}/usage` | Single execution detail |

### Example response — run usage

```json
{
  "run_id": "...",
  "total_prompt_tokens": 12000,
  "total_completion_tokens": 8000,
  "total_tokens": 20000,
  "estimated_cost_usd": "0.142000",
  "agents": [
    {
      "agent_type": "business_analyst",
      "provider": "stub",
      "model_name": "stub-v1",
      "total_tokens": 0,
      "estimated_cost_usd": "0.000000",
      "execution_time_ms": 120
    }
  ]
}
```

---

## 6. Dashboard metrics (frontend)

| Widget | Data source |
|--------|-------------|
| Run cost chip | `GET /runs/{id}/usage` |
| Workspace month-to-date | `GET /workspaces/{id}/usage?from=...` |
| Token sparkline | `GET /workspaces/{id}/usage/daily` |
| Agent breakdown table | Run usage `agents[]` |

Phase 1.5: simple dashboard card on run detail page (stub shows $0.00).

---

## 7. Future billing integration

```mermaid
flowchart LR
    LLM[Agent Call] --> Record[llm_usage INSERT]
    Record --> Agg[Workspace monthly aggregate]
    Agg --> Stripe[Stripe Usage Records Phase 3]
    Agg --> Invoice[Invoice line items]
```

| Phase | Capability |
|-------|------------|
| **1.5** | Record + report + export-ready API |
| **3** | `billing_accounts`, plan limits, Stripe metered billing |
| **3** | Hard cap: reject run if workspace over budget |

**Design hooks:**

- `workspace_id` on every row
- `estimated_cost_usd` uses NUMERIC not float
- Immutable usage rows (no UPDATE; corrections via adjustment row with negative cost)

---

## 8. Multi-provider support

### 8.1 Configuration

```env
DEFAULT_LLM_PROVIDER=stub
OPENAI_MODEL=gpt-4o
ANTHROPIC_MODEL=claude-sonnet-4-20250514
GOOGLE_MODEL=gemini-2.0-flash
```

### 8.2 Run config override

`consultation_runs.config`:

```json
{
  "llm_provider": "openai",
  "llm_model": "gpt-4o",
  "temperature": 0.2
}
```

Usage rows store **actual** provider/model used for that execution (audit trail).

### 8.3 Pricing catalog versioning

`model_pricing` table (optional Phase 1.5 seed):

| provider | model_name | input_per_1m | output_per_1m | effective_from |

`estimated_cost_usd` computed with `effective_from <= created_at`.

---

## 9. Testing

| Test | Assert |
|------|--------|
| Stub agent records usage row | `llm_usage.execution_id` FK valid |
| Run aggregate | Sum matches rows |
| Workspace period | Filters by date |
| Cost calculator | Known model → expected USD |
| Unauthorized workspace | 403 |

---

## 10. Migration impact

- Alembic `002_phase15_jobs_events_usage.py` (combined with Phase 1.5 tables)
- No breaking changes to existing API contracts (additive routes)

---

## 11. Files to implement

| File | Role |
|------|------|
| `infrastructure/persistence/models.py` | `LLMUsageModel` |
| `domain/usage.py` | `UsageRecord` |
| `infrastructure/llm/cost_calculator.py` | Pricing |
| `infrastructure/llm/usage_adapter.py` | Provider normalization |
| `application/usage/service.py` | `UsageService` |
| `api/v1/usage.py` | HTTP routes |
| `agents/engine/execution_engine.py` | Record on complete |

---

*Implementation ADR: `docs/adr/0018-llm-usage-tracking.md` (created during build).*
