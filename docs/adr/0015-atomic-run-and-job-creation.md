# ADR-0015: Atomic Run and Job Creation

## Status
Proposed (Phase 1.5)

## Context
Phase 1 commits the run to PostgreSQL then calls Redis `enqueue()`. Redis failure leaves a permanent `queued` run with no worker pickup.

## Decision
Within a **single database transaction** in `RunService.start_run`:

1. Insert `consultation_runs`
2. Seed `agent_executions`
3. Insert `run_jobs` with `status = pending`

Commit. Worker polls Postgres — **no mandatory Redis step for durability**.

After commit, **best-effort** `RunEventPublisher.publish(run_queued)` for SSE clients. Failure to publish does not affect execution.

The `run_jobs` row **is** the outbox message (no separate `outbox` table in Phase 1.5).

## Consequences
**Positive:** Eliminates DB/Redis split-brain for job creation.  
**Negative:** Slightly longer transaction on hot path (acceptable).

## Alternatives Considered
- **Transactional outbox table + poller:** Equivalent to `run_jobs`; rejected as duplicate.
- **Two-phase commit Redis+PG:** Impractical.

## Future Extension
`LISTEN/NOTIFY` on job insert for sub-second worker wake-up vs poll interval.
