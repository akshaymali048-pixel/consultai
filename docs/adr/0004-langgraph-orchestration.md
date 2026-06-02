# ADR-0004: LangGraph for Agent Orchestration

## Status
Accepted

## Context
Phase 1 requires a pipeline (BA → Architect → CTO) with retries, checkpoints, and future parallel branches (Phase 2).

## Decision
Use **LangGraph** with explicit state models and stub agent nodes in Phase 1 (no LLM calls until Phase 2).

## Consequences
**Positive:** Native checkpoint/resume; clear node boundaries map to `agent_executions` rows.  
**Negative:** Learning curve; dependency on LangGraph release stability.

## Alternatives Considered
- **Raw LangChain LCEL chains:** Rejected — insufficient control flow for retries and partial completion.

## Future Extension
Postgres checkpointer; conditional edges; human-in-the-loop approval nodes.
