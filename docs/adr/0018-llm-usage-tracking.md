# ADR-0018: LLM Usage and Cost Tracking (Phase 1.5)

## Status
Accepted

## Context
Phase 2 introduces real LLM calls across multiple providers. Billing, quotas, and dashboards require per-execution usage persisted before agents go live.

## Decision
Add `llm_usage` table and `UsageService` with provider-agnostic `UsageRecord` + `CostCalculator`. Record usage on every agent completion (including stubs with `provider=stub`, zero cost). Expose aggregation APIs at run and workspace level.

## Consequences
**Positive:** Phase 2 drop-in; workspace billing ready; audit trail per execution.  
**Negative:** Extra write per agent; pricing catalog maintenance.

## Alternatives Considered
- **Only JSONB on executions:** Rejected — poor aggregation and billing queries.
- **External billing only (Stripe meter):** Too late for engineering attribution.

## Future Extension
`model_pricing` admin table; hard budget caps; Stripe metered billing.
