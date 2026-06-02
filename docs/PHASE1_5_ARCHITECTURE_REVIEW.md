# CONSULTAI Phase 1.5 — Architecture Review (Pre-Implementation)

**Review date:** 2026-06-01  
**Reviewers:** Engineering (pre-coding gate)  
**Inputs:** [PHASE1_5_DESIGN.md](./PHASE1_5_DESIGN.md), [PHASE1_AUDIT.md](./PHASE1_AUDIT.md), [COST_TRACKING_DESIGN.md](./COST_TRACKING_DESIGN.md)

---

## 1. Executive summary

Phase 1.5 is **approved to proceed** with one additive scope item (**LLM cost tracking**). The design is internally consistent if implemented in the **recommended sprint order** (atomic jobs → reclaim → DLQ → checkpoint → cancel/retry → SSE → usage).

| Review area | Verdict | Severity |
|-------------|---------|----------|
| Architectural conflicts | **1 conflict** (manageable) | Medium |
| Migration risks | **Controlled** with additive migrations | Low–Medium |
| Performance risks | **Acceptable** to ~1k concurrent runs | Medium at 10k+ |
| Scalability risks | **Documented**; PG queue hotspot | Medium |
| Operational risks | **Improved** vs Phase 1 | Low |

**Gate:** Implementation may start after this review + [PHASE1_5_RISK_REGISTER.md](./PHASE1_5_RISK_REGISTER.md) sign-off.

---

## 2. Approved change review

### 2.1 Durable PostgreSQL job queue — ✅ Approved

| Aspect | Assessment |
|--------|------------|
| Aligns with ADR-0003 (PG SoT) | Yes |
| Replaces weakest Phase 1 component | Yes |
| Conflicts with ADR-0002 (worker split) | No — worker still separate |

**Engineering note:** Remove Redis list code in same PR to avoid dual-queue bugs.

---

### 2.2 Visibility timeout / reclaim — ✅ Approved

| Aspect | Assessment |
|--------|------------|
| Required for R-01 to be meaningful | Yes |
| Default 10 min visibility | Tune via env |

**Risk:** Short timeout → duplicate work. **Mitigation:** Idempotent artifacts + checkpointer.

---

### 2.3 Dead letter queue — ✅ Approved

| Aspect | Assessment |
|--------|------------|
| Ops visibility | Requires runbook query (document in 1.5.6) |
| User-facing | Run shows `failed` with `error_summary` |

---

### 2.4 Worker cancellation — ✅ Approved

| Aspect | Assessment |
|--------|------------|
| Conflicts with checkpoint resume | See §3.1 |
| UX | Honest cancel between nodes |

---

### 2.5 LangGraph checkpointing — ✅ Approved with dependency pin

| Aspect | Assessment |
|--------|------------|
| New dependency | `langgraph-checkpoint-postgres` |
| DB schema | Separate `langgraph` schema |

**Requirement:** Pin versions in `pyproject.toml`; document upgrade path.

---

### 2.6 Agent retry — ✅ Approved

| Aspect | Assessment |
|--------|------------|
| Duplicate artifacts | Must implement upsert in 1.5.3 |
| LLM cost | Each retry attempt → new `llm_usage` row OR `attempt` in metadata (design: **new row per attempt** for audit) |

---

### 2.7 Atomic run + job — ✅ Approved

| Aspect | Assessment |
|--------|------------|
| Must ship with R-01 | Same sprint 1.5.1 |
| Removes Redis enqueue requirement | Simplifies mental model |

---

### 2.8 Real SSE — ✅ Approved

| Aspect | Assessment |
|--------|------------|
| `run_events` + pub/sub dual write | Small consistency risk if PG write fails — log and continue live SSE |
| Frontend scope | New run detail route or panel |

---

### 2.9 Failure recovery tests — ✅ Approved

| Aspect | Assessment |
|--------|------------|
| CI time | +10–20s acceptable |
| Testcontainers | Optional; SQLite sufficient for most cases |

---

### 2.10 LLM cost tracking (additive) — ✅ Approved

| Aspect | Assessment |
|--------|------------|
| Conflicts with Phase 1.5 timeline | Low — schema in shared migration |
| Phase 2 ready | Yes — adapter pattern |
| Stub agents | Record `provider=stub`, cost=0 |

---

## 3. Architectural conflicts

### 3.1 Conflict: Checkpoint resume vs cancel vs job reclaim

**Scenario:** Job reclaimed while run was `cancelled` or partially checkpointed.

| Force | Behavior |
|-------|----------|
| Reclaim | Worker B resumes graph from checkpoint |
| Cancel | `cancel_requested_at` set |

**Resolution (mandatory implementation rule):**

1. Engine **first** checks `cancel_requested_at` and `run_jobs.status == cancelled` before `invoke`.
2. If cancelled, do not resume; finalize as cancelled.
3. If reclaiming, load checkpoint only when `run.status in (running, queued)` and not cancelled.

**Priority:** Critical — document in engine docstring + test T4/T5 combined.

---

### 3.2 Conflict: At-least-once jobs vs exactly-once cost

**Scenario:** Agent node runs twice → two `llm_usage` rows for same execution.

**Resolution:**

- `llm_usage` keyed by `(execution_id, attempt_number)` OR allow multiple rows per execution with `metadata.attempt`.
- Run aggregate uses **SUM** (correct for billing retries).

**Priority:** High — billing accuracy.

---

### 3.3 Conflict: SSE replay vs live pub/sub ordering

**Scenario:** Event persisted after Redis publish → client sees event live but replay misses it.

**Resolution:** **Write `run_events` first**, then Redis publish, in `EventPublisher`.

**Priority:** Medium.

---

### 3.4 No conflict: Redis retirement vs SSE

Redis remains for pub/sub; ADR-0008 still valid. Update ADR-0008 supplement note in Developer Guide.

---

## 4. Migration risks

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Enum addition failures on PG | Low | High | Use additive Alembic only |
| LangGraph schema auto-create | Medium | Medium | Run checkpointer setup migration script in docs |
| Existing `queued` runs without `run_jobs` | Medium | Medium | One-time backfill script: insert pending jobs for orphaned runs |
| Downtime during deploy | Low | Medium | Rolling worker deploy; API backward compatible |
| SQLite tests diverge from PG | Medium | Low | Add one Testcontainers PG job in CI optional job |

**Backfill script (required):**

```sql
INSERT INTO run_jobs (id, run_id, status, ...)
SELECT gen_random_uuid(), id, 'pending', ...
FROM consultation_runs
WHERE status IN ('queued', 'pending')
AND NOT EXISTS (SELECT 1 FROM run_jobs WHERE run_id = consultation_runs.id);
```

---

## 5. Performance risks

| Area | Risk | Threshold | Mitigation |
|------|------|-----------|------------|
| Job claim query | Hot row lock contention | >500 claims/sec | Index `(status, created_at)`; SKIP LOCKED |
| `run_events` insert | Write amp per run | >50 events/run | Batch not needed in 1.5 |
| Checkpointer writes | Large JSON blobs | Long LLM runs | Separate schema; retention job later |
| SSE connections | Memory per API pod | >2k concurrent | Idle timeout; scale API pods |
| Usage aggregation | Full table scan | >1M usage rows | Indexes on `(workspace_id, created_at)` |

**Load test recommendation (post-1.5):** 100 concurrent runs, 3 workers — p95 claim latency &lt; 50ms.

---

## 6. Scalability risks

| Phase 1.5 limit | Beyond limit |
|-----------------|--------------|
| PG as single job queue | Redis Streams or dedicated job service (SQS) |
| Sync SQLAlchemy worker | Async engine or per-node DB sessions |
| Single region Postgres | Read replicas for reporting only |
| In-process worker | Horizontal worker pods + SKIP LOCKED (designed for this) |

**Verdict:** Phase 1.5 supports **horizontal worker scaling** adequately; API SSE is the first horizontal pain point.

---

## 7. Operational risks

| Risk | Before 1.5 | After 1.5 |
|------|------------|-------------|
| Stuck runs | Manual SQL | DLQ + reclaim + runbook |
| Lost jobs | Common | Rare (at-least-once) |
| Cancel dishonest | Yes | Fixed |
| Cost blindness | Total | Workspace/run usage API |
| Observability | Logs only | Events table + structured logs |

**Still missing for GA:** Metrics (Prometheus), tracing, alerting — not Phase 1.5 scope.

---

## 8. Per-change impact summary

| Change | DB | API | Worker | Agent/Engine | Tests |
|--------|----|----|--------|------------|-------|
| PG job queue | +`run_jobs` | start_run TX | claim loop | — | T1,T2 |
| Visibility | columns | — | reclaim | — | T2 |
| DLQ | status enum | — | terminal | — | T3 |
| Cancel | `cancel_requested_at` | cancel | check | between nodes | T4 |
| Checkpoint | `langgraph` schema | — | resume | compile+invoke | T5 |
| Retry | — | POST retry | job retry | node retry | T6 |
| Atomic create | TX | — | — | — | T1 |
| SSE | +`run_events` | async stream | publish order | chunk events | T7 |
| Failure tests | — | — | — | — | all |
| LLM usage | +`llm_usage` | usage routes | — | record | usage tests |

---

## 9. Dependency graph (implementation)

```mermaid
flowchart TD
    A[R-07 Atomic TX] --> B[R-01 PG Queue]
    B --> C[R-02 Visibility]
    C --> D[R-03 DLQ]
    B --> E[R-05 Checkpoint]
    E --> F[R-06 Retry]
    F --> G[R-04 Cancel]
    G --> H[R-08 SSE]
    B --> I[R-10 Usage schema]
    I --> J[R-10 Usage API]
    D --> K[R-09 Tests]
    H --> K
    J --> K
```

---

## 10. Approval conditions

Implementation PRs must satisfy:

1. No Redis `BLPOP` job consumption in production path  
2. Conflict resolutions in §3 implemented with tests  
3. Backfill script for existing queued runs  
4. `llm_usage` populated on every agent completion (stub included)  
5. DEVELOPER_GUIDE + ARCHITECTURE + API.md updated  
6. ADRs 0010–0018 present  

---

## 11. Production-readiness projection

| Metric | Phase 1 | Post-1.5 (target) |
|--------|---------|-------------------|
| Production-readiness | 4.5 | **7.8** |
| Job durability | 3 | 9 |
| Cost observability | 0 | 7 |

Phase 2 (LLM) should not begin until success criteria in PHASE1_5_DESIGN + cost tracking API verified in staging.

---

*Next artifact: implementation (sprints 1.5.1–1.5.6).*
