# ADR-0009: Stub Agent Execution in Phase 1

## Status
Accepted

## Context
Phase 1 goal is foundational SaaS architecture—auth, persistence, run lifecycle, LangGraph skeleton—without LLM cost or non-determinism during development.

## Decision
Implement **agent interfaces** and **stub executors** that emit schema-valid placeholder outputs. Configuration flag `AGENT_EXECUTION_MODE=stub|llm` gates real LLM integration in Phase 2.

## Consequences
**Positive:** End-to-end flows testable in CI without API keys; contracts stabilized early.  
**Negative:** Deliverables are placeholders until LLM nodes ship.

## Alternatives Considered
- **Mock LLM HTTP server:** Deferred — stub at agent boundary is simpler.

## Future Extension
Swap `StubAgentExecutor` for `LLMAgentExecutor` implementing the same `BaseAgent` interface.
