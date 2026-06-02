# CONSULTAI Phase 1.5 — Risk Register

**Status:** Active (pre-implementation)  
**Scope:** Approved Phase 1.5 hardening + LLM cost tracking  
**Related:** [PHASE1_5_DESIGN.md](./PHASE1_5_DESIGN.md), [PHASE1_5_ARCHITECTURE_REVIEW.md](./PHASE1_5_ARCHITECTURE_REVIEW.md), [COST_TRACKING_DESIGN.md](./COST_TRACKING_DESIGN.md)

---

## Scoring legend

| Dimension | 1 | 10 |
|-----------|---|-----|
| **Impact** | Cosmetic / dev-only | Revenue loss, data loss, security breach |
| **Complexity** | Few files, no migration | Multi-service, migration, new deps |

**Priority:** Critical > High > Medium > Low

---

## Summary matrix

| ID | Change | Impact | Complexity | Priority |
|----|--------|--------|------------|----------|
| R-01 | PostgreSQL job queue | 9 | 7 | Critical |
| R-02 | Visibility timeout / reclaim | 9 | 6 | Critical |
| R-03 | Dead letter queue | 8 | 5 | High |
| R-04 | Worker cancellation | 8 | 6 | High |
| R-05 | LangGraph checkpointing | 8 | 8 | Critical |
| R-06 | Agent retry mechanism | 7 | 6 | High |
| R-07 | Atomic run + job creation | 9 | 5 | Critical |
| R-08 | Real SSE streaming | 7 | 6 | High |
| R-09 | Failure recovery tests | 8 | 5 | Critical |
| R-10 | LLM cost & usage tracking | 7 | 6 | High |

---

## Implementation priority matrix

```
                    COMPLEXITY
                 Low    │    High
            ┌──────────┼──────────┐
      High  │ R-07     │ R-01 R-05│
  IMPACT    │ R-03 R-09│ R-02 R-04│
            │ R-10     │ R-06 R-08│
            └──────────┴──────────┘
```

### Recommended execution order

| Sprint | Items | Rationale |
|--------|-------|-----------|
| **1.5.1** | R-07, R-01, R-02 | Foundation: atomic enqueue + durable claim loop |
| **1.5.2** | R-03, R-09 (partial) | DLQ + tests for queue/reclaim |
| **1.5.3** | R-05, R-06 | Checkpointer + retries (engine-heavy) |
| **1.5.4** | R-04, R-09 (partial) | Cancel + cancel tests |
| **1.5.5** | R-08, R-10 | SSE + cost tracking (API/frontend) |
| **1.5.6** | R-09 (complete), docs | Full failure suite, ADRs, Developer Guide |

**Parallelizable after 1.5.1:** R-10 schema can land in 1.5.1 migration; service/API in 1.5.5.

---

## R-01 — Durable PostgreSQL Job Queue

| Field | Detail |
|-------|--------|
| **Failure scenario** | Worker crashes after Redis BLPOP; job message gone; run stuck `running` or never starts. |
| **Root cause** | Destructive dequeue; queue not co-located with run SoT. |
| **Proposed fix** | `run_jobs` table; worker polls PG; retire `RunJobQueue` Redis list. |
| **Complexity** | **7** — migration, repository, worker rewrite, delete old queue code. |
| **Regression risk** | **Medium** — all run starts depend on new path; missed enqueue = no work. |
| **Rollback** | Feature flag `JOB_QUEUE_BACKEND=redis|postgres`; keep Redis queue code one release behind flag. |
| **Testing** | T1 atomic job row; integration claim; no Redis list in CI. |
| **Impact** | **9** |
| **Priority** | **Critical** |

---

## R-02 — Visibility Timeout / Job Reclaim

| Field | Detail |
|-------|--------|
| **Failure scenario** | Worker dies mid-run; job never completes; no other worker picks up work. |
| **Root cause** | No lease/visibility on claimed jobs. |
| **Proposed fix** | `locked_at`, `visibility_timeout_at`, `locked_by`; reclaim when timeout expired. |
| **Complexity** | **6** — SQL claim query + worker heartbeat optional in 1.5.2. |
| **Regression risk** | **Medium** — duplicate execution if timeout too short (at-least-once). |
| **Rollback** | Increase `JOB_VISIBILITY_TIMEOUT_SECONDS` via env without code rollback. |
| **Testing** | T2 advance clock / SQL update timeout → second worker claims. |
| **Impact** | **9** |
| **Priority** | **Critical** |

---

## R-03 — Dead Letter Queue

| Field | Detail |
|-------|--------|
| **Failure scenario** | Poison run retries forever; blocks worker capacity; ops unaware. |
| **Root cause** | No terminal failure state for jobs. |
| **Proposed fix** | `run_jobs.status = dead_letter`; `consultation_runs.failed`; ops query + manual retry API. |
| **Complexity** | **5** — status transitions + metrics hook. |
| **Regression risk** | **Low** — additive state. |
| **Rollback** | Requeue DLQ rows to `pending` via SQL script. |
| **Testing** | T3 force 5 failures → DLQ; run status failed. |
| **Impact** | **8** |
| **Priority** | **High** |

---

## R-04 — Worker Cancellation Support

| Field | Detail |
|-------|--------|
| **Failure scenario** | User cancels; worker completes all agents; artifacts written after cancel. |
| **Root cause** | Cancel only updates run row; engine never reads flag. |
| **Proposed fix** | `cancel_requested_at`; engine check between nodes; skip pending executions. |
| **Complexity** | **6** — engine + API + pending job cancel. |
| **Regression risk** | **Medium** — race if cancel during commit of last node. |
| **Rollback** | Disable cancel checks via `CANCEL_CHECKS_ENABLED=false` (emergency). |
| **Testing** | T4 cancel after agent 1 → agent 3 not run; status cancelled. |
| **Impact** | **8** |
| **Priority** | **High** |

---

## R-05 — LangGraph Checkpointing

| Field | Detail |
|-------|--------|
| **Failure scenario** | Worker restart re-runs BA from scratch; duplicate artifacts; inconsistent state. |
| **Root cause** | In-memory `invoke()` only; `checkpoint_id` unused. |
| **Proposed fix** | `langgraph-checkpoint-postgres`; `thread_id=run_id`; resume on reclaim. |
| **Complexity** | **8** — new dep, schema `langgraph`, engine compile changes, migration order. |
| **Regression risk** | **High** — graph behavior change; version mismatch with langgraph lib. |
| **Rollback** | Pin checkpointer version; `CHECKPOINTING_ENABLED=false` falls back to full re-run (document data cleanup). |
| **Testing** | T5 complete node 1, wipe worker memory, reclaim → node 2 only. |
| **Impact** | **8** |
| **Priority** | **Critical** |

---

## R-06 — Agent Retry Mechanism

| Field | Detail |
|-------|--------|
| **Failure scenario** | Transient DB blip fails entire run; `retry_count` columns unused. |
| **Root cause** | No retry loop in `_run_agent_node`. |
| **Proposed fix** | Exponential backoff per execution; job-level retry on escape exception; `POST /runs/{id}/retry`. |
| **Complexity** | **6** — engine wrapper + idempotent artifacts. |
| **Regression risk** | **Medium** — duplicate artifacts if upsert missing. |
| **Rollback** | `AGENT_MAX_RETRIES=0` disables agent retry. |
| **Testing** | T6 flaky stub fails once then succeeds. |
| **Impact** | **7** |
| **Priority** | **High** |

---

## R-07 — Atomic Run Creation + Queue Registration

| Field | Detail |
|-------|--------|
| **Failure scenario** | DB commit succeeds; Redis enqueue fails; run `queued` forever. |
| **Root cause** | Split transaction across stores. |
| **Proposed fix** | Single TX: run + executions + `run_jobs`; Redis publish after commit (best-effort). |
| **Complexity** | **5** — refactor `RunService.start_run`. |
| **Regression risk** | **Low** if R-01 deployed together. |
| **Rollback** | N/A — strictly improves consistency. |
| **Testing** | T1 no run without job; mock commit failure rolls back all. |
| **Impact** | **9** |
| **Priority** | **Critical** |

---

## R-08 — Real SSE Streaming

| Field | Detail |
|-------|--------|
| **Failure scenario** | UI polls once; misses progress; SSE blocks event loop. |
| **Root cause** | Frontend no EventSource; sync Redis in async route; no replay. |
| **Proposed fix** | `run_events` table; `redis.asyncio`; `Last-Event-ID`; dashboard EventSource; stub `agent_chunk`. |
| **Complexity** | **6** — API async + frontend component + dual write publish. |
| **Regression risk** | **Low** — additive API behavior. |
| **Rollback** | Frontend flag `USE_SSE=false` polls legacy endpoint. |
| **Testing** | T7 EventSource receives ordered events + replay after disconnect. |
| **Impact** | **7** |
| **Priority** | **High** |

---

## R-09 — Failure Recovery Test Suite

| Field | Detail |
|-------|--------|
| **Failure scenario** | Phase 1.5 regressions ship undetected; juniors break claim loop. |
| **Root cause** | Only happy-path tests exist. |
| **Proposed fix** | `tests/test_failure_recovery.py` + CI required checks. |
| **Complexity** | **5** — fixtures for time, flaky agent, SSE client. |
| **Regression risk** | **Low** — tests only. |
| **Rollback** | N/A |
| **Testing** | Self-meta — 8 cases in ADR-0017 + cost tracking tests. |
| **Impact** | **8** |
| **Priority** | **Critical** |

---

## R-10 — LLM Cost & Usage Tracking

| Field | Detail |
|-------|--------|
| **Failure scenario** | Phase 2 LLM spend unbounded; no per-workspace attribution; billing blocked. |
| **Root cause** | No usage persistence; `token_usage` JSONB informal only. |
| **Proposed fix** | `llm_usage` table + `UsageService` + reporting API (see COST_TRACKING_DESIGN.md). |
| **Complexity** | **6** — schema, provider adapters, aggregation queries, API routes. |
| **Regression risk** | **Low** — additive; stub agents record zero-cost rows for pipeline test. |
| **Rollback** | `USAGE_TRACKING_ENABLED=false` skips writes. |
| **Testing** | Record usage on stub simulate; aggregate per run/workspace endpoints. |
| **Impact** | **7** (financial/ops) |
| **Priority** | **High** |

---

## Cross-cutting risks

| Risk | Mitigation |
|------|------------|
| At-least-once duplicate artifacts | Upsert on `(execution_id, artifact_type)` |
| LangGraph + job reclaim double-run | Checkpointer thread_id + job `processing` lease |
| Migration failure on deploy | `alembic upgrade` init container; backward-compatible additive migrations |
| SSE connection exhaustion | Idle timeout 30m; limit concurrent streams per user (Phase 1.5 doc only) |
| `llm_usage` write amplification | Batch insert optional; index `(workspace_id, created_at)` |

---

## Sign-off checklist (pre-merge)

- [ ] All Critical items (R-01, R-02, R-05, R-07, R-09) have passing tests
- [ ] DLQ runbook snippet in DEVELOPER_GUIDE
- [ ] `.env.example` updated for new timeouts and flags
- [ ] ADR 0010–0018 (incl. cost tracking) accepted
- [ ] No Redis list queue references in worker hot path
