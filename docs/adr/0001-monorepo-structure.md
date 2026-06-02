# ADR-0001: Monorepo Structure

## Status
Accepted

## Context
CONSULTAI ships a Next.js frontend, FastAPI API, background worker, and shared documentation. Teams need fast iteration and aligned API contracts.

## Decision
Use a single repository with top-level `frontend/`, `backend/`, `docs/`, `tests/`, and root `docker-compose.yml`.

## Consequences
**Positive:** One PR spans full features; shared release tags; simpler local Docker Compose.  
**Negative:** Larger clone size; requires path-scoped CI jobs later.

## Alternatives Considered
- **Polyrepo:** Rejected due to coordination overhead for a startup-phase product.

## Future Extension
Extract packages (e.g. `@consultai/api-client`) if third-party integrators need SDKs.
