# ADR-0020: LLM Provider Layer

**Status:** Accepted  
**Date:** 2026-06-01

## Context

Phase 2 requires OpenAI, Anthropic, and Google Gemini with unified usage tracking.

## Decision

- Introduce `LLMClient` protocol and provider adapters under `infrastructure/llm/`.
- `get_llm_client()` factory selects provider from settings or run config; falls back to `StubLLMClient` without API keys.
- `LLMAgent` validates JSON output and records usage via existing `UsageService`.

## Consequences

- Optional `pip install -e ".[llm]"` for provider SDKs.
- Agents never import vendor SDKs directly.
- Future `LLMRouter` can wrap `get_llm_client()` without engine changes.
