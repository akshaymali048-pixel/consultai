# CONSULTAI Cost Analytics — Phase 2 Extension

**Status:** Proposed  
**Foundation:** [COST_TRACKING_DESIGN.md](./COST_TRACKING_DESIGN.md) (Phase 1.5 — implemented)  
**Parent:** [PHASE2_DESIGN.md](./PHASE2_DESIGN.md)

---

## 1. Purpose

Extend the existing `llm_usage` pipeline to support **Phase 2 multi-agent runs** with richer analytics: cost per agent, per model, per workspace, and dashboard-ready aggregates — without new billing tables or duplicate tracking systems.

| Principle | Action |
|-----------|--------|
| Single source of truth | `llm_usage` remains authoritative |
| Write path unchanged | Engine → `UsageService.record_usage()` after each agent |
| Read path extended | New aggregation queries + API endpoints |
| Billing | Hooks only; no Stripe in Phase 2 |

---

## 2. What Phase 2 changes

| Aspect | Phase 1.5 | Phase 2 |
|--------|-----------|---------|
| Rows per run | 3 (stub agents) | 8 (full pipeline) |
| Token values | Mostly 0 | Real provider counts |
| Cost | $0.00 stub | Catalog-based USD |
| Parallel agents | N/A | 3 rows in same time window |
| Analytics dimensions | run, workspace, agent | + **model**, + daily breakdown |

**No schema migration required** for MVP — optional index on `(workspace_id, model_name, created_at)`.

---

## 3. Data model (unchanged)

See [COST_TRACKING_DESIGN.md](./COST_TRACKING_DESIGN.md) for full `llm_usage` column spec.

Phase 2 populates:

| Column | Source |
|--------|--------|
| `agent_type` | Includes `planner`, `backend_lead`, etc. |
| `provider` | `openai`, `anthropic`, `google`, `stub` |
| `model_name` | Actual model from `LLMResponse` |
| `prompt_tokens`, `completion_tokens`, `total_tokens` | Adapter-normalized |
| `estimated_cost_usd` | `CostCalculator` at write time |
| `execution_time_ms` | Wall clock per agent node |
| `metadata` | Request ID, retry attempt, pricing version |

### 3.1 Multiple rows per agent

If agent retries successfully after failure, policy:

| Option | Phase 2 choice |
|--------|----------------|
| One row per execution_id | **Yes** — update on retry OR insert with `metadata.attempt` |
| Recommended | **Insert per attempt** for audit; run aggregate sums all |

---

## 4. Aggregation strategy

### 4.1 Per agent (within run)

```sql
SELECT agent_type, provider, model_name,
       SUM(prompt_tokens), SUM(completion_tokens), SUM(total_tokens),
       SUM(estimated_cost_usd), SUM(execution_time_ms)
FROM llm_usage
WHERE run_id = :run_id
GROUP BY agent_type, provider, model_name;
```

**API:** existing `GET /runs/{id}/usage` — extend response with `execution_time_ms_total`.

### 4.2 Per run

```sql
SELECT run_id,
       SUM(total_tokens) AS total_tokens,
       SUM(estimated_cost_usd) AS estimated_cost_usd,
       COUNT(*) AS agent_invocations
FROM llm_usage
WHERE run_id = :run_id
GROUP BY run_id;
```

### 4.3 Per workspace (period)

```sql
SELECT workspace_id,
       SUM(estimated_cost_usd) AS total_cost,
       SUM(total_tokens) AS total_tokens
FROM llm_usage
WHERE workspace_id = :ws_id
  AND created_at >= :from AND created_at < :to
GROUP BY workspace_id;
```

**API:** existing `GET /workspaces/{id}/usage?from=&to=`.

### 4.4 Per model (Phase 2 new)

```sql
SELECT model_name, provider,
       COUNT(*) AS invocations,
       SUM(total_tokens) AS tokens,
       SUM(estimated_cost_usd) AS cost
FROM llm_usage
WHERE workspace_id = :ws_id
  AND created_at >= :from
GROUP BY model_name, provider
ORDER BY cost DESC;
```

**API:** `GET /workspaces/{id}/usage/by-model?from=&to=`

### 4.5 Per agent type (workspace)

```sql
SELECT agent_type,
       SUM(estimated_cost_usd) AS cost,
       SUM(total_tokens) AS tokens,
       AVG(execution_time_ms) AS avg_latency_ms
FROM llm_usage
WHERE workspace_id = :ws_id
  AND created_at >= :from
GROUP BY agent_type
ORDER BY cost DESC;
```

**API:** `GET /workspaces/{id}/usage/by-agent?from=&to=`

### 4.6 Daily series (existing)

`GET /workspaces/{id}/usage/daily?days=30` — extend to include:

- `cost_by_model` breakdown optional query param `?breakdown=model`

### 4.7 Phase 3 materialized view (documented, not built)

```sql
CREATE MATERIALIZED VIEW workspace_usage_daily AS
SELECT workspace_id, DATE(created_at) AS day,
       agent_type, model_name,
       SUM(total_tokens), SUM(estimated_cost_usd)
FROM llm_usage
GROUP BY 1, 2, 3, 4;
```

Refresh nightly for tenants with &gt;100k rows.

---

## 5. Usage reporting architecture

```mermaid
flowchart LR
    subgraph write [Write Path]
        Agent[LLM Agent] --> Engine[Execution Engine]
        Engine --> US[UsageService.record_usage]
        US --> DB[(llm_usage)]
    end

    subgraph read [Read Path]
        API[usage.py routes] --> USR[UsageService aggregates]
        USR --> DB
        API --> Web[Dashboard]
    end

    subgraph future [Phase 3]
        DB --> Stripe[Stripe Meter]
        DB --> Invoice[Invoices]
    end
```

| Layer | File | Role |
|-------|------|------|
| Domain | `domain/usage.py` | `UsageRecord` |
| Infra | `infrastructure/llm/cost_calculator.py` | Pricing catalog |
| Application | `application/usage/service.py` | record + aggregate |
| API | `api/v1/usage.py` | HTTP |

**Phase 2 additions:** methods `get_workspace_usage_by_model()`, `get_workspace_usage_by_agent()`.

---

## 6. Dashboard design

### 6.1 Run detail page (`/runs/[id]`)

| Widget | Data | Visual |
|--------|------|--------|
| Total cost | `GET /runs/{id}/usage` | Currency chip |
| Total tokens | same | Number |
| Agent breakdown | `agents[]` | Horizontal bar chart |
| Latency per agent | `execution_time_ms` | Table column |
| Provider/model | per row | Badge |

### 6.2 Workspace settings (`/workspace/[id]/usage`)

| Widget | Data | Visual |
|--------|------|--------|
| MTD cost | `GET /workspaces/{id}/usage?from=first_of_month` | KPI card |
| Daily spend | `/usage/daily?days=30` | Line chart |
| Cost by agent | `/usage/by-agent` | Donut chart |
| Cost by model | `/usage/by-model` | Table |
| Top expensive runs | New: `/workspaces/{id}/usage/top-runs?limit=10` | Table |

### 6.3 Phase 2 MVP dashboard scope

| Include | Defer |
|---------|-------|
| Run cost + agent table | PDF export |
| Workspace MTD + daily chart | Budget alerts |
| Model breakdown table | Invoice generation |

### 6.4 Wireframe (ASCII)

```
┌─────────────────────────────────────────────────┐
│ Consultation Run abc-123          Status: done  │
├─────────────────────────────────────────────────┤
│  Total: $1.24  │  Tokens: 118,420  │  8 agents │
├─────────────────────────────────────────────────┤
│ Agent          │ Model        │ Tok   │ Cost   │
│ planner        │ gemini-flash │ 3.2k  │ $0.01  │
│ business_analyst│ gemini-flash│ 12k   │ $0.12  │
│ ...            │              │       │        │
│ cto_review     │ gpt-4o       │ 25k   │ $0.45  │
└─────────────────────────────────────────────────┘
```

---

## 7. Multi-provider cost normalization

| Provider | `llm_usage.provider` | Catalog key |
|----------|---------------------|-------------|
| OpenAI | `openai` | `gpt-4o`, `gpt-4o-mini` |
| Anthropic | `anthropic` | `claude-sonnet-4-20250514` |
| Google Gemini | `google` | `gemini-2.0-flash` |
| Stub | `stub` | `stub-v1` ($0) |

**Mixed-provider run:** CTO on GPT-4o, others on Gemini — each row stores **actual** model; run total is sum of rows.

### 7.1 Pricing catalog updates (Phase 2)

Extend `CostCalculator._PRICING` with Phase 2 models. Store `metadata.pricing_version` on each row for historical accuracy when catalog changes.

**Phase 3:** `model_pricing` DB table with `effective_from`.

---

## 8. Future billing hooks

| Hook | Phase | Implementation |
|------|-------|----------------|
| `workspace_id` on every row | 1.5 ✅ | FK |
| Immutable usage rows | 1.5 ✅ | INSERT only |
| `estimated_cost_usd` NUMERIC | 1.5 ✅ | No float |
| Monthly aggregate API | 2 | SQL + endpoint |
| `billing_accounts` table | 3 | Stripe customer link |
| Hard budget cap | 3 | Pre-run check: `SUM(cost) + est > limit` → 402 |
| Stripe metered billing | 3 | Nightly job pushes daily aggregate |
| Adjustment rows | 3 | Negative `estimated_cost_usd` for credits |

```mermaid
flowchart TB
    Usage[llm_usage] --> Agg[Monthly workspace aggregate]
    Agg --> Plan[Workspace plan limits]
    Plan --> Allow[Allow run]
    Plan --> Deny[402 Payment Required]
    Agg --> Stripe[Stripe usage records]
```

### 8.1 Billing-relevant API (Phase 3 preview)

| Endpoint | Purpose |
|----------|---------|
| `GET /workspaces/{id}/billing/summary` | Plan, usage, remaining credit |
| `POST /workspaces/{id}/billing/portal` | Stripe customer portal |

Phase 2 implements **reporting only** — no payment enforcement.

---

## 9. Cost controls (Phase 2 soft limits)

| Control | Mechanism |
|---------|-----------|
| Default cheap model | `DEFAULT_LLM_PROVIDER=google` |
| Per-run override | `config.llm_model` |
| Max output tokens | `config.max_output_tokens` |
| Agent timeout | `LLM_TIMEOUT_SECONDS` |
| Observability | Dashboard MTD — manual ops response |

**Not in Phase 2:** automatic run rejection on budget.

---

## 10. Expected economics (reference)

From [PHASE2_DESIGN.md](./PHASE2_DESIGN.md) §10:

| Scenario | Gemini Flash | GPT-4o |
|----------|--------------|--------|
| Per run | $0.05–$0.15 | $0.50–$1.50 |
| 100 runs/month | $5–$15 | $50–$150 |
| 1000 runs/month | $50–$150 | $500–$1,500 |

**Highest cost agents:** CTO Review → Project Manager → System Architect.

**Cost optimization routing (Phase 2.1):** Planner/QA on Flash; CTO on premium model.

---

## 11. Testing

| Test | Assert |
|------|--------|
| 8 agents → 8 usage rows | Count matches |
| Run aggregate | Sum = row sum |
| by-model endpoint | Groups correctly |
| by-agent endpoint | All agent_types present |
| Mixed providers | Separate rows, correct catalog |
| Stub mode | Zero cost, `provider=stub` |

---

## 12. API summary (Phase 2 full surface)

| Method | Path | Status |
|--------|------|--------|
| GET | `/runs/{id}/usage` | Extend |
| GET | `/workspaces/{id}/usage` | Existing |
| GET | `/workspaces/{id}/usage/daily` | Existing |
| GET | `/workspaces/{id}/usage/by-model` | **New** |
| GET | `/workspaces/{id}/usage/by-agent` | **New** |
| GET | `/workspaces/{id}/usage/top-runs` | **New** (optional MVP) |
| GET | `/executions/{id}/usage` | Existing |

---

## 13. Files to modify (implementation preview)

| File | Change |
|------|--------|
| `application/usage/service.py` | Add aggregate methods |
| `api/v1/usage.py` | New routes |
| `infrastructure/llm/cost_calculator.py` | Expand catalog |
| `frontend/.../runs/[id]/page.tsx` | Agent breakdown table |
| `frontend/.../workspace/usage/page.tsx` | **New** dashboard page |

---

*Phase 2 does not introduce `billing_*` tables. All analytics derive from `llm_usage`.*
