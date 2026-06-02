# ADR-0013: LangGraph PostgreSQL Checkpointer

## Status
Proposed (Phase 1.5)

## Context
Phase 1 runs LangGraph in memory only. Worker restarts cannot resume mid-pipeline; duplicate work and inconsistent `agent_executions` result.

## Decision
Use **LangGraph Postgres checkpointer** in schema `langgraph` (separate from `public` app tables).

- `thread_id` = `str(consultation_run.id)`
- `graph.compile(checkpointer=postgres_saver)`
- On job reclaim after visibility timeout: invoke with existing `thread_id` to resume
- Store latest checkpoint id on `agent_executions.checkpoint_id` after each node

## Consequences
**Positive:** Crash-safe resume; aligns with Phase 2 longer graphs.  
**Negative:** Migration dependency on `langgraph-checkpoint-postgres`; DB growth; workers need checkpointer pool config.

## Alternatives Considered
- **Redis checkpointer:** Faster but second durability model; rejected for consistency with ADR-0010.
- **SQLite checkpointer:** Dev-only; not for multi-worker production.

## Future Extension
Retention job: delete checkpoints for runs older than 90 days archived.
