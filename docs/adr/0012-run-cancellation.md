# ADR-0012: Cooperative Run Cancellation

## Status
Proposed (Phase 1.5)

## Context
Phase 1 sets `consultation_runs.status = cancelled` but the worker continues executing LangGraph nodes, often overwriting status to `completed`.

## Decision
**Authoritative flag:** `consultation_runs.cancel_requested_at` (nullable timestamp).

**API `cancel_run`:**
- Set `cancel_requested_at = NOW()`
- If `run_jobs.status = pending`, mark job `cancelled` (skip worker)
- Publish `run_cancelled` to Redis + persist `run_events`

**Engine:** Before each LangGraph node (and after long operations), if `cancel_requested_at IS NOT NULL`:
- Stop graph execution
- Set run `cancelled`, skip pending executions
- Mark job `completed` (work intentionally stopped, not failed)
- Publish `run_cancelled`

Optional Redis key `consultai:runs:cancel:{run_id}` for low-latency signal; engine always re-reads DB.

## Consequences
**Positive:** User cancel is honest; no wasted stub/LLM work after cancel.  
**Negative:** Cancel mid-node may complete current node before stop (cooperative, not preemptive).

## Alternatives Considered
- **Kill worker process:** Too blunt; affects other jobs.
- **LangGraph interrupt:** Consider Phase 2+ for human-in-the-loop; overkill for 1.5.

## Future Extension
Hard timeout per run (wall clock) for runaway LLM calls.
