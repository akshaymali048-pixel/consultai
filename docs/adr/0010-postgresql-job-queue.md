# ADR-0010: PostgreSQL-Backed Job Queue

## Status
Proposed (Phase 1.5)

## Context
Phase 1 uses Redis `BLPOP`, which removes jobs before processing completes. Worker crashes cause **lost jobs** and runs stuck in `queued` or `running`. Run creation and enqueue are not atomic.

## Decision
Introduce a `run_jobs` table in PostgreSQL. Workers claim work with `FOR UPDATE SKIP LOCKED` and a **visibility timeout** for stale `processing` rows.

Redis list `consultai:runs:queue` is **retired** for job delivery. Redis remains for pub/sub (SSE).

## Consequences
**Positive:** Atomic run + job in one transaction; reclaim after crash; single operational datastore.  
**Negative:** Higher Postgres write load; claim queries need indexing; at-least-once semantics require idempotent nodes.

## Alternatives Considered
- **Redis Streams with consumer groups:** Better throughput, still not atomic with run INSERT without outbox.
- **BRPOPLPUSH:** Still Redis-dependent split-brain with DB.
- **Celery/RQ:** Heavier operational footprint for current team size.

## Future Extension
Shard `run_jobs` by `workspace_id` or move hot queue to Redis Streams if claim latency becomes bottleneck.
