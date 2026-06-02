# ADR-0006: Workspace-Based Multi-Tenancy

## Status
Accepted

## Context
B2B SaaS customers organize teams around shared projects. All resources must be isolated per organization.

## Decision
Introduce **workspaces** as the tenant boundary. Users belong via `workspace_members` with RBAC roles. Every project and run is scoped to a `workspace_id`.

## Consequences
**Positive:** Natural billing unit; supports invites and role-based access in Phase 3.  
**Negative:** Every repository query must enforce workspace membership.

## Alternatives Considered
- **User-only tenancy:** Rejected — does not model team collaboration.

## Future Extension
SSO per workspace; custom roles; row-level security policies in PostgreSQL.
