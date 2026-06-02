# ADR-0002: Separate API and Worker Services

## Status
Accepted

## Context
Consultation runs execute multi-minute LangGraph workflows. Running them inside HTTP request handlers would exhaust connection pools and cause client timeouts.

## Decision
Deploy **FastAPI** (`api`) for REST/SSE and a **Worker** process that dequeues run jobs from Redis and executes the graph.

## Consequences
**Positive:** Independent scaling, failure isolation, predictable API latency.  
**Negative:** Two deployables; requires Redis queue and idempotent job handling.

## Alternatives Considered
- **BackgroundTasks in FastAPI:** Rejected — no persistence across restarts, poor retry semantics.

## Future Extension
Replace Redis list queue with SQS/RabbitMQ; add dead-letter queue and priority lanes per workspace tier.
