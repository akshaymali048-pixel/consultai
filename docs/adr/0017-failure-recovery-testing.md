# ADR-0017: Failure Recovery Test Suite

## Status
Proposed (Phase 1.5)

## Context
Phase 1 has six happy-path tests. Production hardening without automated failure scenarios will regress under Phase 2 LLM integration.

## Decision
Add `tests/test_failure_recovery.py` (and optional Testcontainers integration job) covering:

| ID | Scenario |
|----|----------|
| T1 | Run + job created in one transaction (no job without run) |
| T2 | Job reclaimed after visibility timeout expires |
| T3 | Job lands in DLQ after max attempts |
| T4 | Cancel requested stops before next agent |
| T5 | Checkpoint resume does not re-run completed agent |
| T6 | Agent retry succeeds on second attempt (mock flaky agent) |
| T7 | SSE client receives ordered events including replay |
| T8 | Unhandled engine exception marks run failed and releases job |

CI must run these on every PR touching `worker`, `execution_engine`, or `runs/service`.

## Consequences
**Positive:** Regression safety for 1.5 features; documents expected behavior.  
**Negative:** CI time +5–15s; may need Testcontainers in GitHub Actions.

## Alternatives Considered
- **Manual QA only:** Rejected — too easy to skip.
- **Chaos engineering in prod:** Future; not Phase 1.5.

## Future Extension
Property-based tests for claim loop; load test k6 on SSE.
