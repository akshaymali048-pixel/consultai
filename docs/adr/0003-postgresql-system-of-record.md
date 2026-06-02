# ADR-0003: PostgreSQL as System of Record

## Status
Accepted

## Context
The platform stores users, workspaces, projects, versioned runs, agent executions, and structured artifacts requiring ACID guarantees and relational integrity.

## Decision
Use **PostgreSQL 16** with SQLAlchemy 2.0 ORM and Alembic migrations.

## Consequences
**Positive:** JSONB for agent payloads, mature tooling, read replicas in production.  
**Negative:** Schema migrations must be carefully managed at scale.

## Alternatives Considered
- **MongoDB:** Rejected — weaker cross-entity constraints for multi-tenant SaaS.

## Future Extension
Partition `audit_events`; archive old runs to object storage; LangGraph checkpointer schema in same cluster.
