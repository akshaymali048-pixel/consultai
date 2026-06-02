# OpenAI Validation Gate — Failure Analysis (Sprint 3.6)

**Source:** `docs/reports/openai_validation_results.json`  
**Generated:** 2026-06-01T14:59:49Z  
**Gate decision:** `3. REQUIRES DISCOVERY REWORK`  
**Pilot:** Failed — remaining 17 scenarios were **not** run.

---

## Executive summary

The gate did **not** fail because OpenAI returned low-quality consulting text. It failed because **no discovery agent completed successfully** in any pilot scenario. There is **zero token usage**, **zero cost**, **no LLM usage rows**, and **no required artifacts** (Consultation Plan, BRD, Architecture Design). Runs ended in `failed` status after ~46–54 seconds each.

Preflight passed (API key present), but **runtime OpenAI execution did not produce billable, persisted completions** for Planner, Business Analyst, or System Architect.

---

## 1. Exact failure reason

| Layer | Finding |
|-------|---------|
| **Primary** | **Pipeline execution failure** — `status: "failed"`, `validation_status: "failed"` on all 3 runs. |
| **Evidence** | `total_tokens: 0`, `total_cost_usd: "0"`, `agent_usage: {}` (empty for every scenario). |
| **Artifacts** | Only `consultation_package` present; missing `consultation_plan`, `brd`, `architecture_doc`, `shared_context`, `user_stories`, etc. |
| **Schema** | `schema_validation_ok: false` — no completed `output_payload` on all three agent executions. |
| **Gate flags** | `cost_tracking_ok: false`, `openai_validated: false`, `checkpoint_recovery_ok: false`, `artifact_validation_pct: 0.0%`. |
| **Pilot** | `pilot_passed: false` → full 20-scenario suite blocked. |

**Most likely root cause (inferred from symptoms, not stored in JSON):**

OpenAI API calls for model **`gpt-5-mini`** failed before a successful completion was recorded—e.g. invalid/unknown model ID, unsupported request parameters (`max_tokens` vs `max_completion_tokens`, `temperature`, JSON mode), or repeated errors through agent retry/backoff (~15–18s per agent × 3 agents ≈ 45–55s wall time).

The results file does **not** include per-agent `error_message` text. To see the exact API error string, inspect `agent_executions.error_message` for the run IDs below (e.g. via DB or run detail API after a failed run).

**What this is not:**

- Not a hallucination-driven gate failure (`critical_hallucination_count: 0`).
- Not a “quality below 4.0” failure on real LLM artifacts—the reported category scores are **heuristic scores on missing/empty outputs**, not a review of full OpenAI-generated JSON.

---

## 2. Which scenarios failed

All **3 pilot scenarios** failed. No other scenarios were executed.

| # | Scenario ID | Title | Run ID | Runtime |
|---|-------------|-------|--------|---------|
| 1 | `food_delivery` | CampusBite Food Delivery | `6be05966-de8d-4125-864c-5a85f801fd74` | 54.3s |
| 2 | `hospital_mgmt` | CareFlow Hospital Management | `d06461d8-4d20-4fac-ab05-fab753e46853` | 48.5s |
| 3 | `crm_saas` | PipelineHQ CRM | `f7207d90-a529-40f3-a94d-fee170f1b33a` | 45.6s |

---

## 3. Which agents failed

| Agent | Failed? | Evidence |
|-------|---------|----------|
| **Planner** | **Yes** (critical) | No planner entry in `agent_usage`; no consultation plan / shared context artifacts. |
| **Business Analyst** | **Yes** (critical) | No BA in `agent_usage`; no BRD / user stories artifacts. |
| **System Architect** | **Yes** (critical) | No architect in `agent_usage`; no architecture doc artifacts. |

Because the discovery graph is **sequential** (Planner → BA → Architect), a failure at **Planner** prevents downstream agents from producing valid persisted outputs. The uniform **0 tokens** across all scenarios indicates **none** of the three agents recorded a successful `LLMUsageModel` row—consistent with **all agents failing** or the run aborting before usage persistence.

**First failure point (expected):** Planner (first node in `v2-phase2-discovery`).

---

## 4. Quality scores

Scores below are from the gate’s **automated rubric** (`openai_scoring.py`). With empty/failed executions, they reflect **missing or incomplete structured output**, not a full OpenAI quality review.

### Summary averages

| Agent | Average score | Gate threshold | Pass? |
|-------|---------------|----------------|-------|
| Planner | **3.25** | ≥ 4.0 | ❌ |
| Business Analyst | **2.44** | ≥ 4.0 | ❌ |
| System Architect | **2.58** | ≥ 4.0 | ❌ |

### Per scenario (composite agent averages)

| Scenario | Planner | BA | Architect |
|----------|---------|-----|-----------|
| CampusBite Food Delivery | 3.25 | 2.50 | 2.62 |
| CareFlow Hospital Management | 3.25 | 2.33 | 2.49 |
| PipelineHQ CRM | 3.25 | 2.50 | 2.62 |

### Category breakdown (averages across 3 scenarios)

**Planner**

| Category | Score |
|----------|-------|
| Domain Understanding | 2.50 |
| Complexity Analysis | 3.50 |
| Context Quality | 3.00 |
| Requirement Discovery | 4.00 |

**Business Analyst**

| Category | Score |
|----------|-------|
| Functional Requirements | 2.17 |
| Non-Functional Requirements | 2.70 |
| User Stories | 2.70 |
| Acceptance Criteria | 2.17 |

**System Architect**

| Category | Score |
|----------|-------|
| Technology Selection | 1.86 |
| Architecture Quality | 2.03 |
| Database Design | 3.16 |
| Scalability Planning | 2.65 |
| Security Considerations | 3.16 |

**Note:** Identical Planner scores (3.25) on Food Delivery and CRM, and near-identical category grids across scenarios, support the conclusion that scoring ran on **the same failure mode** (empty/invalid payload), not distinct OpenAI content per idea.

---

## 5. Validation errors

| Check | Result | Detail |
|-------|--------|--------|
| Run status | ❌ | `failed` (all 3) |
| `validation_status` | ❌ | `failed` |
| Schema validation | ❌ | `schema_validation_ok: false` |
| Required artifacts | ❌ | `artifacts_ok: false` |
| Artifact validation % | ❌ | **0.0%** (threshold ≥ 95%) |
| Cost tracking | ❌ | `cost_tracking_ok: false` |
| Token tracking | ❌ | `total_tokens: 0` everywhere |
| OpenAI validated | ❌ | `openai_validated: false` |
| Checkpoint recovery | ❌ | `checkpoint_recovery_ok: false` |
| Critical hallucinations | ✅ | Count = 0 (N/A — no real outputs to judge) |
| Pilot pass | ❌ | `pilot_passed: false` |

**Missing artifacts (expected vs actual)**

| Expected deliverable | Artifact type | Present? |
|---------------------|---------------|----------|
| Consultation Plan | `consultation_plan` | ❌ |
| Shared Context | `shared_context` | ❌ |
| BRD | `brd` | ❌ |
| User Stories | `user_stories` | ❌ |
| Architecture Design | `architecture_doc` | ❌ |
| Database Design | `database_schema` | ❌ |
| Package shell | `consultation_package` | ✅ (only artifact listed) |

---

## 6. Generated outputs (Planner, BA, Architect)

**No successful outputs were persisted** for any agent in the JSON report.

| Agent | `agent_usage` | `output_payload` (in report) | Markdown artifacts |
|-------|---------------|------------------------------|-------------------|
| Planner | Absent | Not captured in results JSON | Not generated |
| Business Analyst | Absent | Not captured | Not generated |
| System Architect | Absent | Not captured | Not generated |

The gate script reads `AgentExecutionModel.output_payload` after the run. With `schema_validation_ok: false` and empty `agent_usage`, executions either:

- never reached `COMPLETED` with validated JSON, or  
- failed with an exception before usage/artifact persistence.

**There is nothing in `openai_validation_results.json` to quote as Planner/BA/Architect LLM text** — only downstream heuristic scores derived from empty or partial state.

To recover any raw error text after the fact, use run IDs above and inspect execution rows for `error_message` and `status` (expected: `failed` / `retrying`).

---

## 7. Recommended fix

Operational and configuration steps only (no code changes per Sprint 3.6 scope).

### A. Confirm the exact API error (first step)

1. Re-run one scenario or open the failed run in your DB/API.  
2. Read `agent_executions` for run `6be05966-de8d-4125-864c-5a85f801fd74` (or any pilot run).  
3. Check **`error_message`** on the **Planner** execution first.

Typical messages for this failure shape:

- `The model 'gpt-5-mini' does not exist`  
- `Unsupported parameter: 'max_tokens'` / `'temperature'`  
- `401` / `429` authentication or rate limit  

### B. Fix model and environment

| Action | Why |
|--------|-----|
| Set `OPENAI_MODEL=gpt-4o-mini` or `gpt-4o` in `.env` | `gpt-5-mini` may not be enabled on your account or may require different API parameters. |
| Keep `DEFAULT_LLM_PROVIDER=openai` and `AGENT_EXECUTION_MODE=llm` | Already correct in preflight. |
| Re-run: `python scripts/run_openai_validation_gate.py` | Confirms tokens & cost &gt; 0 before trusting quality scores. |

### C. Validate success before quality review

A **successful** pilot run should show:

- `total_tokens` &gt; 0 per scenario  
- `agent_usage` with three keys: `planner`, `business_analyst`, `system_architect`  
- `artifacts` including `consultation_plan`, `brd`, `architecture_doc`  
- `schema_validation_ok: true`, `artifacts_ok: true`  
- `status: "completed"`  

Only after that should you interpret Planner/BA/Architect scores or prompt refinements.

### D. Prompt / discovery rework (only after execution works)

If live runs succeed but scores stay below 4.0, then apply [OPENAI_PROMPT_REVIEW.md](./OPENAI_PROMPT_REVIEW.md) and [PROMPT_REFINEMENT_PLAN.md](./PROMPT_REFINEMENT_PLAN.md). **Current failure does not require prompt rework first** — it requires **working OpenAI completions**.

### E. Sprint 4 readiness

| Criterion | Current state |
|-----------|----------------|
| Specialist agents (BE/FE/QA/PM/CTO) | Correctly **not** enabled — stay in stub mode. |
| Sprint 4 approval | **Blocked** until gate shows live tokens, artifacts ≥ 95%, and agent averages ≥ 4.0 on **real** outputs. |

---

## Decision mapping

| Approval option | Applies now? |
|-----------------|--------------|
| 1. APPROVED FOR SPRINT 4 | No |
| 2. APPROVED WITH PROMPT REFINEMENT | No — execution must work first |
| **3. REQUIRES DISCOVERY REWORK** | **Yes** — fix OpenAI runtime/model, re-run pilot, then reassess quality |

---

*Analysis derived solely from `docs/reports/openai_validation_results.json` and terminal run summary (pilot FAIL, exit code 0 on script, decision 3).*
