# ADR-0014: Two-Level Retry (Agent + Job)

## Status
Proposed (Phase 1.5)

## Context
`agent_executions.retry_count` / `max_retries` are unused. Transient LLM/DB errors should not immediately fail entire runs. Worker-level failures need separate retry from per-agent failures.

## Decision

### Level 1 — Agent retry (inside execution engine)
For each agent node, on recoverable error:
- Increment `agent_executions.retry_count`
- If `< max_retries`, exponential backoff (2s, 4s, 8s), retry same node
- Else mark execution `failed`, continue to partial run or stop based on policy

Recoverable: network timeout, rate limit, DB connection blip.  
Non-recoverable: validation error, cancel requested.

### Level 2 — Job retry (run_jobs)
On unhandled exception escaping `execute()`:
- Increment `run_jobs.attempt_count`
- Reset job to `pending` if under `max_attempts`
- Else DLQ (ADR-0011)

### Resume API
`POST /v1/runs/{id}/retry`:
- Allowed when run `failed`, `partial`, or `cancelled`
- Creates new `run_jobs` row OR resets existing dead-letter job after ops review
- Resumes from LangGraph checkpoint (not full re-seed unless `force=true` query param)

## Consequences
**Positive:** Matches columns already in schema; reduces support burden.  
**Negative:** At-least-once may duplicate artifacts — mitigated by upsert on `(execution_id, artifact_type)`.

## Alternatives Considered
- **LangGraph only retry policies:** Use alongside, not instead of DB-visible retry counts.
- **Single-level retry:** Insufficient for worker crash vs agent error.

## Future Extension
Jittered backoff; workspace-tier max_retries.
