# CONSULTAI LLM Provider Architecture

**Status:** Proposed (Phase 2)  
**Parent:** [PHASE2_DESIGN.md](./PHASE2_DESIGN.md)  
**Related:** [COST_TRACKING_DESIGN.md](./COST_TRACKING_DESIGN.md), ADR-0021 (planned)

---

## 1. Design goals

| Goal | Approach |
|------|----------|
| Multi-provider | OpenAI, Anthropic, Google Gemini via adapters |
| Config-driven selection | Env defaults + per-run `config` override |
| Unified interface | Single `LLMClient` protocol |
| Unified usage | All adapters return `LLMResponse` + `UsageRecord` |
| Unified errors | Map provider exceptions → `LLMError` hierarchy |
| Future routing | `LLMRouter` optional layer; not required in Phase 2 MVP |
| No agent coupling | Agents depend on `LLMClient`, not SDKs |

---

## 2. Layer diagram

```mermaid
flowchart TB
    subgraph agents [Agent Layer]
        LLMAgent[LLMAgent subclasses]
    end

    subgraph app [Application]
        Factory[llm_factory.get_client]
    end

    subgraph infra [Infrastructure]
        Protocol[LLMClient Protocol]
        OpenAI[OpenAIAdapter]
        Anthropic[AnthropicAdapter]
        Gemini[GeminiAdapter]
        Stub[StubLLMClient]
        Cost[CostCalculator]
    end

    subgraph external [External APIs]
        OAPI[api.openai.com]
        AAPI[api.anthropic.com]
        GAPI[generativelanguage.googleapis.com]
    end

    LLMAgent --> Factory
    Factory --> Protocol
    Protocol --> OpenAI
    Protocol --> Anthropic
    Protocol --> Gemini
    Protocol --> Stub
    OpenAI --> OAPI
    Anthropic --> AAPI
    Gemini --> GAPI
    LLMAgent --> Cost
```

---

## 3. Core types (`app/infrastructure/llm/`)

### 3.1 `LLMRequest`

```python
class LLMRequest(BaseModel):
    system_prompt: str
    user_prompt: str
    model: str | None = None          # override default
    temperature: float = 0.2
    max_output_tokens: int = 4096
    response_format: Literal["text", "json"] = "json"
    metadata: dict = {}
```

### 3.2 `LLMResponse`

```python
class LLMResponse(BaseModel):
    content: str
    usage: UsageRecord
    provider: str
    model_name: str
    latency_ms: int
    raw: dict = {}                    # redacted provider payload
```

### 3.3 `LLMClient` protocol

```python
class LLMClient(Protocol):
    provider: str

    def complete(self, request: LLMRequest) -> LLMResponse: ...

    async def complete_async(self, request: LLMRequest) -> LLMResponse: ...
```

Phase 2 worker uses **sync** `complete()` inside agent nodes; async available for future streaming endpoint.

### 3.4 Error hierarchy

```python
class LLMError(Exception): ...
class LLMRateLimitError(LLMError): ...
class LLMTimeoutError(LLMError): ...
class LLMAuthError(LLMError): ...
class LLMInvalidRequestError(LLMError): ...
class LLMProviderError(LLMError): ...
```

Engine maps errors to retry policy (see AGENT_WORKFLOW_V2.md).

---

## 4. Provider adapters

### 4.1 OpenAI (`OpenAIAdapter`)

| Aspect | Detail |
|--------|--------|
| SDK | `openai` official Python SDK |
| API | Chat Completions (`response_format` JSON mode when structured) |
| Usage mapping | `response.usage.prompt_tokens`, `completion_tokens` |
| Provider key | `openai` |
| Default model env | `OPENAI_MODEL=gpt-4o` |

**Error mapping:**

| SDK error | Mapped to |
|-----------|-----------|
| RateLimitError | `LLMRateLimitError` |
| APITimeoutError | `LLMTimeoutError` |
| AuthenticationError | `LLMAuthError` |
| BadRequestError | `LLMInvalidRequestError` |

---

### 4.2 Anthropic (`AnthropicAdapter`)

| Aspect | Detail |
|--------|--------|
| SDK | `anthropic` |
| API | Messages API |
| Usage mapping | `message.usage.input_tokens`, `output_tokens` |
| Provider key | `anthropic` |
| Default model env | `ANTHROPIC_MODEL=claude-sonnet-4-20250514` |

JSON output: system prompt instructs JSON-only; optional tool-free parsing.

---

### 4.3 Google Gemini (`GeminiAdapter`)

| Aspect | Detail |
|--------|--------|
| SDK | `google-generativeai` |
| API | `generate_content` |
| Usage mapping | `usage_metadata.prompt_token_count`, `candidates_token_count` |
| Provider key | `google` |
| Default model env | `GOOGLE_MODEL=gemini-2.0-flash` |

**Note:** Provider string `google` matches existing `CostCalculator` catalog key.

---

### 4.4 Stub (`StubLLMClient`)

| Aspect | Detail |
|--------|--------|
| Purpose | CI, local dev without API keys |
| Behavior | Returns deterministic JSON from fixture or template |
| Usage | Zero tokens, `provider=stub` |
| Selection | `AGENT_EXECUTION_MODE=stub` |

---

## 5. Factory and configuration

### 5.1 Settings (`app/config/settings.py`)

```env
AGENT_EXECUTION_MODE=stub|llm
DEFAULT_LLM_PROVIDER=google
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
GOOGLE_API_KEY=
OPENAI_MODEL=gpt-4o
ANTHROPIC_MODEL=claude-sonnet-4-20250514
GOOGLE_MODEL=gemini-2.0-flash
LLM_TIMEOUT_SECONDS=120
LLM_MAX_RETRIES=3
```

### 5.2 Factory (`llm_factory.py`)

```python
def get_llm_client(
    provider: str | None = None,
    *,
    mode: str | None = None,
) -> LLMClient:
    mode = mode or settings.agent_execution_mode
    if mode == "stub":
        return StubLLMClient()
    provider = provider or settings.default_llm_provider
    match provider:
        case "openai": return OpenAIAdapter(...)
        case "anthropic": return AnthropicAdapter(...)
        case "google": return GeminiAdapter(...)
        case _: raise ValueError(f"Unknown provider: {provider}")
```

### 5.3 Per-run override

`consultation_runs.config`:

```json
{
  "llm_provider": "anthropic",
  "llm_model": "claude-sonnet-4-20250514",
  "temperature": 0.1,
  "max_output_tokens": 8192
}
```

`LLMAgent.execute()` resolves client once per invocation from `context.config`.

---

## 6. Agent integration (`LLMAgent`)

```mermaid
sequenceDiagram
    participant Engine
    participant LLMAgent
    participant Client as LLMClient
    participant Usage as UsageService

    Engine->>LLMAgent: execute(context)
    LLMAgent->>LLMAgent: render prompt template
    LLMAgent->>Client: complete(LLMRequest)
    Client-->>LLMAgent: LLMResponse
    LLMAgent->>LLMAgent: validate_output(JSON)
    LLMAgent-->>Engine: AgentResult + token_usage
    Engine->>Usage: record_usage(UsageRecord)
```

**`LLMAgent` base** (extends `BaseAgent`):

| Method | Role |
|--------|------|
| `build_prompt(context) -> LLMRequest` | Agent-specific |
| `execute(context) -> AgentResult` | Calls client, validates, builds artifacts |
| `output_schema` | Pydantic model |

**No SDK imports in agent implementations.**

---

## 7. Usage tracking integration

Every `LLMResponse.usage` is a `UsageRecord`:

```python
UsageRecord(
    provider="openai",
    model_name="gpt-4o",
    prompt_tokens=1200,
    completion_tokens=800,
    total_tokens=2000,
    execution_time_ms=3400,
    metadata={"request_id": "..."},
)
```

Engine passes to `UsageService.record_usage()` — **unchanged from Phase 1.5**.

| Aggregation | Phase 2 change |
|-------------|----------------|
| Per agent | Real tokens |
| Per run | Sum of 8 agents |
| Per workspace | Existing SQL |
| Per model | New endpoint (COST_ANALYTICS.md) |

---

## 8. Structured output strategy

Phase 2 uses **JSON mode where available** (OpenAI); otherwise prompt-enforced JSON + Pydantic validation.

| Step | Action |
|------|--------|
| 1 | Prompt requires JSON matching schema |
| 2 | Parse `response.content` |
| 3 | `output_schema.model_validate(parsed)` |
| 4 | On failure → `LLMInvalidResponseError` → retry policy |

**Optional Phase 2.1:** `instructor` or native schema binding — evaluate after MVP stability.

---

## 9. Future model routing (`LLMRouter`)

Not implemented in Phase 2 MVP. Extension point:

```python
class LLMRouter:
    def select_client(self, agent_type: AgentType, complexity: str) -> LLMClient:
        # e.g. planner → gpt-4o, qa → gemini-flash
        ...
```

**Hook location:** `get_llm_client()` accepts optional `agent_type` parameter.

| Routing criterion | Example |
|-------------------|---------|
| Agent type | CTO → premium model |
| Planner complexity | Enterprise → gpt-4o |
| Workspace tier | Phase 3 billing plan |
| Budget remaining | Phase 3 cap |

---

## 10. Security and observability

| Concern | Policy |
|---------|--------|
| API keys | Env only; never in DB or logs |
| Prompt logging | `LOG_LEVEL=DEBUG` gated; disable in prod |
| PII | Product idea in prompts — tenant-scoped retention policy |
| Request IDs | Store in `llm_usage.metadata` |
| Timeouts | `LLM_TIMEOUT_SECONDS` per call |

---

## 11. Dependencies (`pyproject.toml`)

| Package | Purpose |
|---------|---------|
| `openai` | OpenAI adapter |
| `anthropic` | Anthropic adapter |
| `google-generativeai` | Gemini adapter |

Pin versions in implementation PR. Optional: `tenacity` for retry (or reuse engine backoff).

---

## 12. Testing strategy

| Test | Scope |
|------|-------|
| `test_stub_llm_client.py` | Deterministic JSON |
| `test_openai_adapter.py` | Mock HTTP / VCR |
| `test_usage_normalization.py` | Each adapter → UsageRecord |
| `test_cost_calculator.py` | Provider keys match |
| Integration (staging) | Single real call per provider, skipped in CI |

---

## 13. File layout

```
backend/app/infrastructure/llm/
├── __init__.py
├── client.py           # Protocol, LLMRequest, LLMResponse, errors
├── factory.py          # get_llm_client()
├── openai_adapter.py
├── anthropic_adapter.py
├── gemini_adapter.py
├── stub_client.py
└── cost_calculator.py  # existing

backend/app/agents/implementations/
├── llm_agent.py        # LLMAgent base
├── llm_planner.py
├── ...
```

---

*Prefer this architecture over introducing LangChain LLM wrappers — keeps stack aligned with LangGraph-only orchestration.*
