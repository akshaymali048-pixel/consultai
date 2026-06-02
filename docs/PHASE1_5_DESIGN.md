# CONSULTAI Phase 1.5 — Production Hardening Design

**Status:** Proposed (no implementation code yet)  
**Prerequisite:** Phase 1 foundation complete  
**Explicitly out of scope:** Phase 2 agents (LLM, Backend/Frontend/QA/PM), exports, Chroma RAG, billing

---

## 1. Purpose

Phase 1.5 hardens the **run execution pipeline** and **client observability** so the platform can survive worker crashes, network blips, duplicate API calls, and user cancellations—without adding new consulting agents.

| Phase 1.5 deliverable | Maps to audit P0 item |
|----------------------|------------------------|
| Durable job processing | Lost jobs on BLPOP |
| Dead letter queue (DLQ) | Poison / repeated failures |
| Worker cancellation | Cancel vs worker race |
| LangGraph checkpointing | No resume after crash |
| Retry recovery | `max_retries` unused |
| Atomic run + enqueue | DB/Redis split-brain |
| Real SSE integration | Frontend polls; SSE unused |
| Failure recovery testing | 6 tests, no chaos paths |

---

## 2. Current failure modes (as-is)

### 2.1 Job queue — destructive dequeue

**Today:** `RunJobQueue` uses `RPUSH` + `BLPOP`. The moment a worker pops a message, it disappears from the queue.

```mermaid
sequenceDiagram
    participant API
    participant Redis as Redis List
    participant Worker
    participant DB as PostgreSQL

    API->>DB: INSERT run (status=queued)
    API->>Redis: RPUSH job
    Note over API,Redis: If Redis fails here → run stuck queued forever
    Worker->>Redis: BLPOP (message removed)
    Worker->>Worker: crash before execute completes
    Note over Worker,DB: Job gone. Run may stay running or queued with no worker
```

| Failure | User-visible symptom | Data state |
|---------|---------------------|------------|
| Redis down after DB commit | Run created, never executes | `queued`, no job |
| Worker crash after BLPOP | Run stuck `running` or partial | Job lost |
| Two API instances race | Two runs enqueued (guard helps only same project active) | Duplicate work possible |
| Worker slow, user double-clicks | Second run rejected if first still active; if first failed silently, confusion | Inconsistent |

### 2.2 No dead letter path

If `ConsultationExecutionEngine.execute()` raises before updating status, the worker logs and continues. The run may remain `running` indefinitely. There is no queue for jobs that failed after max attempts or unrecoverable errors.

### 2.3 Cancellation is cosmetic

**Today:** `RunService.cancel_run()` sets `consultation_runs.status = cancelled` and publishes `run_cancelled`. The worker **never reads** this flag. A graph in flight runs to completion and may overwrite `cancelled` with `completed`.

### 2.4 LangGraph — no checkpoint persistence

**Today:** `graph.compile().invoke(state)` runs in memory. `agent_executions.checkpoint_id` is never set. On worker restart, the entire graph re-runs from the first agent (if a new job were enqueued), or the run is orphaned.

### 2.5 Retry columns unused

`agent_executions.retry_count` and `max_retries` exist but the engine does not loop or schedule retries. A single exception marks the execution `failed` and may leave the run `partial` without a recovery API.

### 2.6 Split transaction: database vs Redis

`start_run()` commits the DB transaction, **then** calls `RunJobQueue.enqueue()`. These are not atomic.

```
COMMIT (run exists) → enqueue fails → permanent queued run with no job
```

### 2.7 SSE — implemented on server, unused on client

**Today:** `GET /runs/{id}/stream` subscribes to Redis pub/sub with **sync** `get_message` inside an async generator. The dashboard calls `getRun()` once after start—no `EventSource`, no `agent_chunk` events (stubs do not stream anyway).

| SSE failure mode | Effect |
|----------------|--------|
| Client connects late | Misses earlier events (no replay) |
| API pod restart | Connection drops; no resume |
| Blocking Redis in async route | Latency under concurrent streams |

### 2.8 Testing gaps

Tests mock Redis for API tests and run the engine in-process. There is no automated proof for: crash mid-run, DLQ routing, cancel between nodes, outbox redelivery, or SSE contract.

---

## 3. Proposed architecture (Phase 1.5 target)

### 3.1 High-level change

**Shift job durability from Redis list to PostgreSQL.** Keep Redis for **ephemeral pub/sub** (live SSE fan-out). Optionally mirror events to Postgres for replay.

```mermaid
flowchart TB
    subgraph clients [Clients]
        Web[Next.js]
    end

    subgraph api_tier [API Tier]
        API[FastAPI]
    end

    subgraph worker_tier [Worker Tier]
        W1[Worker 1]
        W2[Worker N]
    end

    subgraph data [Data Tier]
        PG[(PostgreSQL)]
        Redis[(Redis Pub/Sub)]
    end

    Web -->|REST + SSE| API
    API -->|TX: run + job + optional event| PG
    API -->|publish progress| Redis
    W1 -->|SKIP LOCKED claim job| PG
    W2 -->|SKIP LOCKED claim job| PG
    W1 -->|checkpoint + executions| PG
    W1 -->|publish progress| Redis
    API -->|SSE subscribe| Redis
    Redis -->|events| Web
```

### 3.2 New / changed data structures

#### Table: `run_jobs` (durable queue in PostgreSQL)

| Column | Purpose |
|--------|---------|
| `id` | Job UUID |
| `run_id` | FK → `consultation_runs` |
| `status` | `pending`, `processing`, `completed`, `failed`, `dead_letter` |
| `attempt_count` | Delivery attempts |
| `max_attempts` | Default 5 |
| `locked_by` | Worker instance id |
| `locked_at` | Claim timestamp |
| `visibility_timeout_at` | Reclaim if worker dies |
| `last_error` | Last failure message |
| `created_at`, `updated_at` | Audit |

**Claim pattern:**

```sql
UPDATE run_jobs
SET status = 'processing', locked_by = :worker_id, locked_at = NOW(),
    visibility_timeout_at = NOW() + interval '10 minutes'
WHERE id = (
  SELECT id FROM run_jobs
  WHERE status = 'pending'
     OR (status = 'processing' AND visibility_timeout_at < NOW())
  ORDER BY created_at
  FOR UPDATE SKIP LOCKED
  LIMIT 1
)
RETURNING *;
```

#### Table: `run_events` (optional but recommended for SSE replay)

| Column | Purpose |
|--------|---------|
| `id` | Monotonic/bigserial |
| `run_id` | FK |
| `event_type` | `agent_started`, etc. |
| `payload` | JSONB |
| `created_at` | For `Last-Event-ID` |

#### LangGraph: `langgraph` schema (checkpointer tables)

Managed by `langgraph-checkpoint-postgres` (or equivalent). Stores graph state per `thread_id` = `run_id`.

#### Redis keys (retained, simplified)

| Key / channel | Role |
|---------------|------|
| `consultai:runs:events:{run_id}` | Pub/sub for live SSE only |
| `consultai:runs:cancel:{run_id}` | Cancel signal (TTL 24h) — fast path |
| ~~`consultai:runs:queue`~~ | **Removed** for job delivery |

#### Column addition: `consultation_runs.cancel_requested_at`

Authoritative cancel flag (Redis is cache/signal; DB is source of truth for engine).

---

## 4. Proposed fixes (by task)

### Task 1 — Durable job processing

**Fix:** PostgreSQL-backed job queue with `FOR UPDATE SKIP LOCKED`, visibility timeout, and at-least-once delivery.

| Step | Behavior |
|------|----------|
| API `start_run` | Same transaction: insert `consultation_runs`, seed executions, insert `run_jobs` status=`pending` |
| Worker loop | Claim job → execute engine → mark job `completed` |
| Worker crash | After visibility timeout, job returns to claimable pool |
| Success | Job `completed`; run `completed` / `partial` / `failed` per engine |

**ADR:** [0010-postgresql-job-queue.md](adr/0010-postgresql-job-queue.md)

### Task 2 — Dead letter queue

**Fix:** After `attempt_count >= max_attempts`, set `run_jobs.status = dead_letter`, `consultation_runs.status = failed`, `error_summary` populated. Admin API (internal) or runbook query lists DLQ. No infinite reclaim loop.

Optional: Redis list `consultai:runs:dlq` as mirror for alerting—Postgres remains SoT.

**ADR:** [0011-dead-letter-queue.md](adr/0011-dead-letter-queue.md)

### Task 3 — Worker cancellation support

**Fix:** Dual-layer cancel:

1. **API** sets `cancel_requested_at` on run + `run_jobs` status cancelled if still `pending` + publish `run_cancelled`
2. **Engine** between each LangGraph node: if cancel requested → stop graph, set run `cancelled`, mark pending executions `skipped`, ACK job

Redis cancel key optional for sub-second worker wake-up.

**ADR:** [0012-run-cancellation.md](adr/0012-run-cancellation.md)

### Task 4 — LangGraph checkpointing

**Fix:** `PostgresSaver` checkpointer bound at `graph.compile(checkpointer=...)`. `thread_id = str(run_id)`. On resume after reclaim, `graph.invoke(None, config={"configurable": {"thread_id": run_id}})` continues from last checkpoint.

Populate `agent_executions.checkpoint_id` from checkpoint metadata after each node.

**ADR:** [0013-langgraph-postgres-checkpointer.md](adr/0013-langgraph-postgres-checkpointer.md)

### Task 5 — Retry recovery

**Fix:** Per-agent retry inside engine wrapper (before marking `failed`):

| Attempt | Delay (stub/LLM-agnostic) |
|---------|---------------------------|
| 1 | immediate |
| 2 | 2s |
| 3 | 4s |

If `retry_count >= max_retries` → execution `failed`, run may become `partial`; job-level retry via `run_jobs.attempt_count` for total worker failures (network, DB down).

**Resume API (Phase 1.5):** `POST /runs/{id}/retry` — re-queues job only for failed agents or resumes from checkpoint (design: failed-only retry to avoid duplicate artifacts).

**ADR:** [0014-agent-and-job-retry.md](adr/0014-agent-and-job-retry.md)

### Task 6 — Atomic run creation + enqueue

**Fix:** Single DB transaction in `start_run`:

```
BEGIN
  INSERT consultation_runs
  INSERT agent_executions (seed)
  INSERT run_jobs (pending)
COMMIT
-- After commit: publish run_queued to Redis (best-effort)
```

If Redis publish fails, run still processable—worker polls Postgres. **Outbox pattern satisfied by `run_jobs` table** (no separate outbox table needed if job row is the message).

**ADR:** [0015-atomic-run-and-job-creation.md](adr/0015-atomic-run-and-job-creation.md)

### Task 7 — Real SSE streaming integration

**Fix (backend):**

- Use `redis.asyncio` for pub/sub in `stream_run`
- Append each published event to `run_events` (same transaction as publish or async write)
- Support `Last-Event-ID` header → replay from `run_events` then live subscribe

**Fix (frontend):**

- `RunViewer` component with `EventSource`
- Dashboard navigates to run detail or inline panel on start
- Handle `agent_started`, `agent_completed`, `run_completed`, `run_cancelled`, `run_failed`

**Stub agents:** Emit synthetic `agent_chunk` events (split markdown into 3–5 chunks) so SSE path is tested before LLM.

**ADR:** [0016-sse-replay-and-async-redis.md](adr/0016-sse-replay-and-async-redis.md)

### Task 8 — Failure recovery testing

**Fix:** New test module `tests/test_failure_recovery.py` + optional `tests/integration/` with Testcontainers Postgres/Redis.

| Test case | Proves |
|-----------|--------|
| `test_run_job_created_in_same_transaction` | Atomic run + job |
| `test_job_reclaimed_after_visibility_timeout` | Durable reclaim |
| `test_job_moves_to_dlq_after_max_attempts` | DLQ |
| `test_cancel_stops_before_next_agent` | Cancellation |
| `test_checkpoint_resume_skips_completed_agents` | Checkpointer |
| `test_agent_retry_then_success` | Retry |
| `test_sse_receives_events_in_order` | SSE + pub/sub |
| `test_crash_marks_run_failed` | Engine `finally` updates run |

**ADR:** [0017-failure-recovery-testing.md](adr/0017-failure-recovery-testing.md)

---

## 5. Tradeoffs

### 5.1 PostgreSQL queue vs Redis Streams

| Criterion | PostgreSQL `run_jobs` | Redis Streams |
|-----------|----------------------|---------------|
| Atomicity with run row | Native same TX | Requires outbox anyway |
| Ops complexity | One system | Two systems |
| Throughput | ~hundreds claims/sec OK | Higher |
| Visibility timeout | SQL `UPDATE` | `XCLAIM` |
| Team familiarity | High (already Alembic) | Medium |

**Decision:** PostgreSQL primary queue for Phase 1.5. Revisit Redis Streams at >500 concurrent runs/sec if DB becomes hot spot.

### 5.2 Checkpointer in same database

| Pro | Con |
|-----|-----|
| One backup/restore story | Checkpoint blobs grow |
| Transactional with executions | Schema migration coupling |
| Official LangGraph support | Postgres load during long runs |

**Decision:** Dedicated `langgraph` schema; retention job archives checkpoints >30 days.

### 5.3 `run_events` table vs pub/sub only

| Pro | Con |
|-----|-----|
| SSE reconnect / Last-Event-ID | Extra writes (~10 events/run) |
| Audit trail | Storage |

**Decision:** Add `run_events` in 1.5—low volume in stub phase, critical for UX before LLM lengthens runs.

### 5.4 At-least-once delivery semantics

Workers may **duplicate** node side effects if crash happens after commit but before job ACK. Mitigations:

- Idempotent node handlers (upsert artifacts by `execution_id + artifact_type`)
- LangGraph checkpoint deduplication
- Document in runbook

**We accept at-least-once** over exactly-once (requires distributed transactions with LLM APIs—impractical).

### 5.5 Complexity budget

Phase 1.5 **adds** tables, worker claim logic, checkpointer, and tests. It **removes** Redis list queue and reduces split-brain. Net complexity ↑ for juniors but ↓ incident rate.

---

## 6. Production-readiness improvement estimate

| Dimension | Phase 1 | Phase 1.5 (est.) | Notes |
|-----------|---------|------------------|-------|
| Job durability | 3/10 | **8/10** | PG queue + visibility timeout |
| Run lifecycle correctness | 5/10 | **8/10** | Cancel + finally blocks |
| Observability (user) | 4/10 | **7/10** | SSE wired; replay |
| Observability (ops) | 3/10 | **6/10** | DLQ query; still no metrics |
| Recovery / resume | 2/10 | **7/10** | Checkpoints + retry API |
| Security | 6.5/10 | **6.5/10** | Unchanged in 1.5 |
| Scale ceiling | 5/10 | **6.5/10** | PG queue OK to ~1k concurrent runs |
| Test confidence | 6/10 | **8/10** | Failure suite |
| **Overall production-readiness** | **4.5/10** | **7.5/10** | Ready for Phase 2 LLM load |
| **Overall codebase quality** | **7.2/10** | **8.0/10** | Less accidental complexity after queue removal |

**Not yet GA after 1.5:** rate limiting, S3 artifacts, RS256 JWT, multi-region, billing, LLM cost controls—that remains Phase 2–3.

---

## 7. Updated request flow (Phase 1.5)

```mermaid
sequenceDiagram
    participant U as User
    participant W as Next.js
    participant A as FastAPI
    participant PG as PostgreSQL
    participant R as Redis
    participant K as Worker

    U->>W: Start consultation
    W->>A: POST /projects/{id}/runs
    A->>PG: BEGIN run + executions + run_job
    A->>PG: COMMIT
    A->>R: PUBLISH run_queued (best-effort)
    A-->>W: 202 run_id
    W->>A: GET /runs/{id}/stream (SSE)
    A->>R: SUBSCRIBE + replay from run_events

    K->>PG: CLAIM run_job (SKIP LOCKED)
    K->>PG: Load run, check cancel_requested_at
    K->>K: LangGraph invoke with checkpointer
    loop Each agent
        K->>PG: Update execution, artifacts, checkpoint
        K->>R: PUBLISH agent_*
        K->>PG: INSERT run_events
        K->>PG: Check cancel_requested_at
    end
    K->>PG: run completed, run_job completed
    K->>R: PUBLISH run_completed
    A-->>W: SSE run_completed
```

---

## 8. Implementation phases (when approved)

| Sprint | Deliverables |
|--------|----------------|
| **1.5a** | Migration `run_jobs`, `run_events`, `cancel_requested_at`; atomic `start_run`; remove Redis list queue |
| **1.5b** | Worker claim loop, visibility timeout, DLQ, crash `finally` |
| **1.5c** | Checkpointer schema + engine integration |
| **1.5d** | Cancel + per-agent retry + `POST /runs/{id}/retry` |
| **1.5e** | Async SSE + `run_events` replay + frontend EventSource |
| **1.5f** | Failure recovery test suite + RUNBOOK.md update |

**No Phase 2 agent code in any sprint.**

---

## 9. Related documents

| Document | Role |
|----------|------|
| [PHASE1_AUDIT.md](PHASE1_AUDIT.md) | Baseline gaps |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Updated diagram § Phase 1.5 |
| [adr/0010](adr/0010-postgresql-job-queue.md) – [0017](adr/0017-failure-recovery-testing.md) | Decisions |
| [DEVELOPER_GUIDE.md](DEVELOPER_GUIDE.md) | Update after implementation |

---

## 10. Approval gate

Proceed to implementation when stakeholders agree:

1. PostgreSQL as primary job queue (Redis pub/sub only for SSE)
2. At-least-once semantics with idempotent artifact writes
3. `run_events` table for SSE replay
4. Sprint order in §8

Reply **"Approved — implement Phase 1.5"** to begin coding.
