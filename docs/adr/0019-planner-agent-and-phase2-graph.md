# ADR-0019: Planner Agent and Phase 2 Graph

**Status:** Accepted  
**Date:** 2026-06-01

## Context

Phase 2 requires an eight-agent consulting pipeline with Planner as the context entry point.

## Decision

- Add `AgentType.PLANNER` and `build_phase2_graph()` with graph version `v2-phase2-full`.
- Planner produces `shared_context` consumed by all downstream agents via `AgentContext.upstream_outputs`.
- Graph topology is **static**; Planner does not dynamically rewire nodes.

## Consequences

- New Alembic migration extends PostgreSQL enums.
- `RunRepository._seed_executions()` seeds 8 rows for Phase 2 runs.
- Phase 1 runs remain on `v1-phase1` when `GRAPH_VERSION` is set accordingly.
