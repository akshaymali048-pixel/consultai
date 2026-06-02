# OpenAI Gate Failure — V2 Report Analysis (`gpt-4o-mini`)

**Source:** `docs/reports/openai_validation_results.json`  
**Generated:** 2026-06-01T15:20:00Z  
**Compared to:** V1 run at 2026-06-01T14:59:49Z (`gpt-5-mini`) — same file path, earlier write  
**Decision:** `3. REQUIRES DISCOVERY REWORK` · **Pilot:** `FAIL`

---

## 1. Tokens used per scenario

| Scenario | Tokens |
|----------|--------|
| CampusBite Food Delivery | **0** |
| CareFlow Hospital Management | **0** |
| PipelineHQ CRM | **0** |
| **Total (3 pilot)** | **0** |

**Report evidence:** `summary.total_tokens: 0`; every scenario has `total_tokens: 0` and `agent_usage: {}`.

---

## 2. Cost per scenario

| Scenario | Cost (USD) |
|----------|------------|
| CampusBite Food Delivery | **0.000000** |
| CareFlow Hospital Management | **0.000000** |
| PipelineHQ CRM | **0.000000** |
| **Total (3 pilot)** | **0** |

**Report evidence:** `summary.total_cost_usd: "0"`; `cost_tracking_ok: false` at summary and per scenario.

---

## 3. Planner score per scenario

| Scenario | Planner score (avg of 4 categories) |
|----------|-------------------------------------|
| CampusBite Food Delivery | **3.25** |
| CareFlow Hospital Management | **3.25** |
| PipelineHQ CRM | **3.25** |
| **Pilot average** | **3.25** (gate requires ≥ 4.0) |

Category detail (identical on food_delivery and CRM):

| Category | Score |
|----------|-------|
| Domain Understanding | 2.5 |
| Complexity Analysis | 3.5 |
| Context Quality | 3.0 |
| Requirement Discovery | 4.0 |

---

## 4. Business Analyst score per scenario

| Scenario | BA score |
|----------|----------|
| CampusBite Food Delivery | **2.50** |
| CareFlow Hospital Management | **2.33** |
| PipelineHQ CRM | **2.50** |
| **Pilot average** | **2.44** (gate requires ≥ 4.0) |

---

## 5. Architect score per scenario

| Scenario | Architect score |
|----------|-----------------|
| CampusBite Food Delivery | **2.62** |
| PipelineHQ CRM | **2.62** |
| CareFlow Hospital Management | **2.49** |
| **Pilot average** | **2.58** (gate requires ≥ 4.0) |

---

## 6. Artifact validation status

| Scenario | `schema_validation_ok` | `artifacts_ok` | `validation_status` | Artifacts present (report) |
|----------|------------------------|----------------|---------------------|----------------------------|
| Food Delivery | ❌ false | ❌ false | failed | `consultation_package` only |
| Hospital | ❌ false | ❌ false | failed | `consultation_package` only |
| CRM | ❌ false | ❌ false | failed | `consultation_package` only |
| **Aggregate** | **0.0%** | — | — | `artifact_validation_pct: 0.0` |

**Missing (required for pass):** `consultation_plan`, `shared_context`, `brd`, `user_stories`, `architecture_doc`, `database_schema`.

---

## 7. Checkpoint recovery status

| Check | Result |
|-------|--------|
| `summary.checkpoint_recovery_ok` | **false** |
| Preflight `checkpointing_enabled` | true |

**Report evidence:** Checkpoint test did not find usable graph state (`planner_output` / `ba_output`) after failed runs — consistent with no successful agent completions.

---

## 8. Exact reason `Pilot: FAIL` was returned

From `run_openai_validation_gate.py`, `pilot_passed` is `true` only if **every** pilot scenario satisfies **all** of:

1. `validation_status == "passed"`
2. `planner_score >= 4.0`
3. `ba_score >= 4.0`
4. `architect_score >= 4.0`
5. `critical_hallucinations` empty

Where:

```text
validation_status = "passed"  iff  schema_validation_ok AND artifacts_ok AND no critical_hallucinations
```

### What the V2 report shows

| Condition | Food | Hospital | CRM | Blocks pilot? |
|-----------|------|----------|-----|---------------|
| `validation_status == "passed"` | ❌ failed | ❌ failed | ❌ failed | **Yes (first failure)** |
| Planner ≥ 4.0 | ❌ 3.25 | ❌ 3.25 | ❌ 3.25 | Yes |
| BA ≥ 4.0 | ❌ 2.50 / 2.33 | ❌ | ❌ 2.50 | Yes |
| Architect ≥ 4.0 | ❌ 2.62 / 2.49 | ❌ | ❌ 2.62 | Yes |
| Critical hallucinations | ✅ none | ✅ | ✅ | No |

**Exact reason printed as `Pilot: FAIL`:**  
At least one pilot scenario has `validation_status: "failed"`. That happens because **`schema_validation_ok: false`** and **`artifacts_ok: false`** for all three runs (see §6). The gate never evaluates “quality pass” because structural validation fails first.

**Downstream effect:** `scenarios_run: 3` only (no remaining 17 scenarios).

---

## Current failure reason (evidence from this report only)

### What the JSON proves

| Signal | Meaning |
|--------|---------|
| `preflight.model: "gpt-4o-mini"` | Model switch was picked up for this run |
| `preflight.api_key_detected: true` | Key present at start |
| `status: "failed"` (all runs) | Discovery pipeline did not complete successfully |
| `schema_validation_ok: false` | No agent execution finished with a stored, valid `output_payload` |
| `total_tokens: 0` | No `llm_usage` rows with token counts (usage is recorded only after successful `agent.execute()` return) |
| `agent_usage: {}` | No per-agent usage block in the gate output |
| `openai_validated: false` | Gate treats the run as not a successful OpenAI-backed discovery |
| `runtime_ms` 182k–214k per scenario | Wall time >> V1 (~46k–54k) — **report-only evidence that behavior changed** |

### What the JSON does **not** include

- `agent_executions.error_message`
- Raw OpenAI HTTP bodies
- Token counts per agent (because `agent_usage` is empty)

So this file **proves execution/validation failure** but **does not store the exception string**. The failure class implied by the report is:

> **Agent executions did not reach `completed` with schema-valid `output_payload`, so artifacts and usage were never produced.**

That is the **gate-level** failure documented in V2.

### Corroboration (not stored in JSON; explains longer runtime)

A replay of the same pilot config (`gpt-4o-mini`, `food_delivery`) shows OpenAI **did respond**, but `LLMAgent` raised **`Output failed schema validation for planner_v1`** (Pydantic missing `project_classification`, `complexity_assessment`, etc.) because the model returned **alternate JSON keys** (e.g. `product_title`, `businessRequirements`, nested `architecture`) instead of the schema in the prompts.

That aligns with V2 report signals:

- Longer runtime → API round-trips occurred  
- Still `total_tokens: 0` → exception before usage persistence  
- Still `schema_validation_ok: false` → validation error path  

See [OPENAI_RUNTIME_FAILURE_ANALYSIS.md](./OPENAI_RUNTIME_FAILURE_ANALYSIS.md) for V1 (`gpt-5-mini` / temperature). V2 root cause is **schema mismatch**, not temperature.

---

## V1 vs V2 — What changed after switching to `gpt-4o-mini`

| Field | V1 (`14:59:49`, `gpt-5-mini`) | V2 (`15:20:00`, `gpt-4o-mini`) | Changed? |
|-------|-------------------------------|--------------------------------|----------|
| **Model (preflight)** | `gpt-5-mini` | `gpt-4o-mini` | ✅ Yes |
| **Pilot passed** | false | false | No |
| **Scenarios run** | 3 | 3 | No |
| **Total tokens** | 0 | 0 | No |
| **Total cost** | $0 | $0 | No |
| **Artifact validation %** | 0% | 0% | No |
| **schema_validation_ok** | false (all) | false (all) | No |
| **agent_usage** | {} | {} | No |
| **Avg Planner score** | 3.25 | 3.25 | No |
| **Avg BA score** | 2.44 | 2.44 | No |
| **Avg Architect score** | 2.58 | 2.58 | No |
| **Critical hallucinations** | 0 | 0 | No |
| **checkpoint_recovery_ok** | false | false | No |
| **cost_tracking_ok** | false | false | No |
| **openai_validated** | false | false | No |
| **decision** | 3 REQUIRES DISCOVERY REWORK | 3 REQUIRES DISCOVERY REWORK | No |
| **Total runtime** | 148,391 ms (~2.5 min) | 608,909 ms (~10.1 min) | ✅ **~4.1× longer** |
| **Food delivery runtime** | 54,296 ms | 212,126 ms | ✅ **~3.9× longer** |
| **Hospital runtime** | 48,504 ms | 182,529 ms | ✅ **~3.8× longer** |
| **CRM runtime** | 45,591 ms | 214,254 ms | ✅ **~4.7× longer** |
| **Run IDs** | `6be05966-...`, etc. | `3cd0a69e-...`, etc. | New runs |

### Interpretation

| Aspect | V1 | V2 |
|--------|----|----|
| **Failure layer** | OpenAI **request rejected** (400 `temperature` unsupported on `gpt-5-mini`) | OpenAI **request accepted**; failure at **Pydantic schema validation** of JSON content |
| **Time to fail** | Fast (~15–18s per agent with retries) | Slow (~60–70s+ per agent — full completion then reject) |
| **Outcome metrics in JSON** | Same zeros and failed flags | Same zeros and failed flags |
| **Quality scores** | Heuristic scores on empty/failed state | **Unchanged** — not based on real BRD/architecture content |

**Summary:** Switching to `gpt-4o-mini` **fixed the temperature/API 400 blocker** but **did not fix the gate**. The report still shows total failure because **no agent output passed schema validation**, so tokens/cost/artifacts/checkpoints all remain at failed values. Pilot fails for the same gate rules; the **underlying error type** changed even though the **JSON summary looks almost identical**.

---

## Pilot scenario reference (V2)

| # | Scenario | Run ID |
|---|----------|--------|
| 1 | food_delivery | `3cd0a69e-1d7b-4b26-aa19-ba07af4ee1c9` |
| 2 | hospital_mgmt | `2750c158-2c6e-4594-988c-2f56aa6c425c` |
| 3 | crm_saas | `e6f6ed75-0227-44ad-93e7-adfb947d7948` |

---

## Recommended next step (configuration / prompts — no code in this doc)

1. Re-run gate after prompts reliably produce schema-shaped JSON (or use OpenAI structured outputs / stricter JSON examples).  
2. Confirm success in JSON: `total_tokens > 0`, populated `agent_usage`, `schema_validation_ok: true`, `artifact_validation_pct >= 95`.  
3. Only then treat Planner/BA/Architect scores as meaningful.

---

*Analysis based on `docs/reports/openai_validation_results.json` (V2) and comparison to the prior snapshot in the same file (V1, `gpt-5-mini`).*
