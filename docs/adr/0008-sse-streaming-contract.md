# ADR-0008: Server-Sent Events for Run Progress

## Status
Accepted

## Context
Users need live feedback during long agent runs without polling.

## Decision
Expose `GET /v1/runs/{id}/stream` as **SSE**. Worker publishes events to Redis; API subscribes and forwards to clients.

## Consequences
**Positive:** Simple one-way streaming; works through standard HTTP proxies.  
**Negative:** Unidirectional only; reconnect logic required on client.

## Alternatives Considered
- **WebSockets:** Rejected for Phase 1 — unnecessary bidirectional complexity.

## Future Extension
Stream authentication via short-lived stream tokens; event replay from last `Last-Event-ID`.
