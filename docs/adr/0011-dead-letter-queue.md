# ADR-0011: Dead Letter Queue for Run Jobs

## Status
Proposed (Phase 1.5)

## Context
Jobs that repeatedly fail (worker exceptions, invalid state, poison runs) must not block the claim loop or retry forever.

## Decision
When `run_jobs.attempt_count >= run_jobs.max_attempts`:

1. Set `run_jobs.status = dead_letter`
2. Set `consultation_runs.status = failed` with `error_summary`
3. Emit `run_failed` event to Redis + `run_events`
4. Expose DLQ via SQL/runbook; optional `GET /internal/jobs/dead-letter` for ops (admin-only, Phase 1.5)

No automatic retry from DLQ without manual `POST /runs/{id}/retry` after ops review.

## Consequences
**Positive:** Poison messages isolated; queue stays healthy.  
**Negative:** Requires operational playbooks to requeue DLQ items.

## Alternatives Considered
- **Redis DLQ list only:** Rejected — not authoritative alongside PG runs.
- **Infinite retry:** Rejected — cost and stuck workers.

## Future Extension
Alerting (PagerDuty) on DLQ insert rate per workspace.
