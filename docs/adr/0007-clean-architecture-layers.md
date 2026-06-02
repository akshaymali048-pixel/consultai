# ADR-0007: Clean Architecture Layering

## Status
Accepted

## Context
The codebase must remain maintainable as agents, integrations, and persistence strategies evolve.

## Decision
Organize backend code into **domain** (entities/enums), **application** (use cases), **infrastructure** (SQLAlchemy, Redis), **api** (HTTP), and **agents** (LangGraph).

## Consequences
**Positive:** Testable use cases; swappable infrastructure; clear boundaries.  
**Negative:** More files than a minimal tutorial app.

## Alternatives Considered
- **Flat FastAPI modules:** Rejected — does not scale to dozens of agents and integrations.

## Future Extension
CQRS read models for analytics; event bus for domain events.
