# ADR-0016: SSE with Event Persistence and Async Redis

## Status
Proposed (Phase 1.5)

## Context
SSE endpoint exists but uses blocking Redis calls in async FastAPI. Frontend polls `GET /runs/{id}` once. Late-connecting clients miss events.

## Decision

1. **Persist** every published event to `run_events` (run_id, event_type, payload JSONB, created_at).
2. **SSE handler** uses `redis.asyncio` pub/sub.
3. **Replay:** On connect, if `Last-Event-ID` header present, stream `run_events` where `id > last_id`, then subscribe live.
4. **Frontend:** `EventSource` on run detail; update execution stepper from events.
5. **Stub agents:** Emit `agent_chunk` events (synthetic chunks) to validate pipeline before LLM streaming in Phase 2.

## Consequences
**Positive:** Reliable UX for long runs; fixes async blocking; testable contract.  
**Negative:** ~10–50 extra rows per run; SSE connections still consume API memory (mitigate with timeout).

## Alternatives Considered
- **WebSockets:** Rejected in ADR-0008; SSE sufficient.
- **Poll-only:** Rejected — poor UX for Phase 2 latency.

## Future Extension
CDN not applicable; consider dedicated "stream" service if SSE connections >10k.
