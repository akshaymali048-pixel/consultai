# ADR-0021: Consultation Package and Artifacts API

**Status:** Accepted  
**Date:** 2026-06-01

## Context

Phase 2 must deliver a recoverable ten-section consultation package.

## Decision

- Persist artifacts in existing `agent_artifacts` with version increments on update.
- `finalize_package` node writes `consultation_package` manifest on CTO execution.
- Expose `GET /runs/{id}/artifacts`, `GET /runs/{id}/artifacts/{type}`, `GET /runs/{id}/package`.

## Consequences

- No separate blob store in Phase 2.
- Frontend can list artifacts and download package manifest from API.
