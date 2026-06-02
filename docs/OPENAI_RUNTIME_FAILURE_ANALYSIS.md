# OpenAI Runtime Failure Analysis — Run `6be05966-de8d-4125-864c-5a85f801fd74`

**Scenario:** CampusBite Food Delivery (`food_delivery`)  
**Report source:** `docs/reports/openai_validation_results.json`  
**Inspection date:** 2026-06-01  
**Method:** Forensic reproduction (original run used SQLite `:memory:` — execution rows were not persisted after the gate script exited).

Reproduction used the **same configuration as the failed gate run**: `OPENAI_MODEL=gpt-5-mini`, `DEFAULT_LLM_PROVIDER=openai`, `AGENT_EXECUTION_MODE=llm`, same `food_delivery` product idea and discovery graph. Symptoms match the original run (0 tokens, ~54s runtime, all agents failed).

---

## Root cause (one line)

**OpenAI HTTP 400:** `gpt-5-mini` rejects `temperature=0.2`; only the model default (`1`) is allowed.

---

## 1. `agent_executions.error_message`

For run `6be05966-de8d-4125-864c-5a85f801fd74`, the gate JSON shows `agent_usage: {}` and no stored messages. Reproduced executions record **the same error on all three agents**:

### Planner

```
Error code: 400 - {'error': {'message': "Unsupported value: 'temperature' does not support 0.2 with this model. Only the default (1) value is supported.", 'type': 'invalid_request_error', 'param': 'temperature', 'code': 'unsupported_value'}}
```

| Field | Value |
|-------|-------|
| `status` | `failed` |
| `retry_count` | `3` (max retries exhausted) |
| `output_payload` | absent |

### Business Analyst

Same `error_message` as Planner (identical 400 body).

| Field | Value |
|-------|-------|
| `status` | `failed` |
| `retry_count` | `3` |
| `output_payload` | absent |

### System Architect

Same `error_message` as Planner (identical 400 body).

| Field | Value |
|-------|-------|
| `status` | `failed` |
| `retry_count` | `3` |
| `output_payload` | absent |

### Run-level `error_summary`

```json
[
  {"agent": "planner", "error": "Error code: 400 - {'error': {'message': \"Unsupported value: 'temperature' does not support 0.2 with this model. Only the default (1) value is supported.\", 'type': 'invalid_request_error', 'param': 'temperature', 'code': 'unsupported_value'}}"},
  {"agent": "business_analyst", "error": "<same>"},
  {"agent": "system_architect", "error": "<same>"}
]
```

**First failing agent:** **Planner** (runs first in `v2-phase2-discovery`; BA and Architect fail on the same request parameter when invoked).

---

## 2. OpenAI response error

| Field | Value |
|-------|-------|
| HTTP status | **400** Bad Request |
| OpenAI `type` | `invalid_request_error` |
| OpenAI `code` | `unsupported_value` |
| OpenAI `param` | **`temperature`** |
| OpenAI `message` | `Unsupported value: 'temperature' does not support 0.2 with this model. Only the default (1) value is supported.` |

**SDK exception (raw):**

```
openai.BadRequestError: Error code: 400 - {'error': { ... }}
```

**Mapped application exception:**

```
app.infrastructure.llm.client.LLMInvalidRequestError
```

(No completion body — request rejected before generation; **0 prompt/completion tokens** billed.)

---

## 3. Stack trace

```
Traceback (most recent call last):
  File ".../openai_adapter.py", line 70, in complete
    response = self._create_completion(model, kwargs, request.max_output_tokens)
  File ".../openai_adapter.py", line 49, in _create_completion
    return self._client.chat.completions.create(**attempt)
  File ".../openai/resources/chat/completions/completions.py", line 1215, in create
    return self._post(...)
  File ".../openai/_base_client.py", line 1105, in request
    raise self._make_status_error_from_response(err.response) from None
openai.BadRequestError: Error code: 400 - {'error': {'message': "Unsupported value: 'temperature' does not support 0.2 with this model. Only the default (1) value is supported.", ...}}

The above exception was the direct cause of the following exception:

  File ".../openai_adapter.py", line 72, in complete
    raise _map_openai_error(exc) from exc
app.infrastructure.llm.client.LLMInvalidRequestError: Error code: 400 - { ... same error body ... }
```

**Call chain:**

1. `ConsultationExecutionEngine._run_agent_node`  
2. `LLMAgent.execute` → `get_llm_client("openai").complete(LLMRequest)`  
3. `OpenAIAdapter.complete` → `OpenAIAdapter._create_completion`  
4. `openai.chat.completions.create(**kwargs)` → **400**

---

## 4. Failed model name

| Setting | Value at gate time |
|---------|-------------------|
| `OPENAI_MODEL` (env / preflight) | **`gpt-5-mini`** |
| Per-request override | none (`context.config.llm_model` unset) |
| Provider | `openai` |

Confirmed in `openai_validation_results.json` → `preflight.model: "gpt-5-mini"`.

---

## 5. Failed request payload summary

Representative **Planner** request (first failure; BA/Architect use the same parameter shape with larger user prompts).

| Field | Value |
|-------|-------|
| **API** | `POST /v1/chat/completions` |
| **model** | `gpt-5-mini` |
| **temperature** | **`0.2`** ← rejected parameter |
| **response_format** | `{"type": "json_object"}` |
| **max_output_tokens** | `4096` (sent as `max_tokens` or `max_completion_tokens` per adapter retry) |
| **messages[0].role** | `system` |
| **messages[0].content length** | ~496 characters (`planner_v1` system prompt) |
| **messages[1].role** | `user` |
| **messages[1].content length** | ~503 characters (CampusBite food delivery idea + config reference) |
| **template_id** | `planner_v1` |
| **metadata.agent_type** | `planner` |

**User prompt theme (summary):** Campus food delivery — group ordering, tracking, meal plans, lunch rush, mobile-first, split payments.

**BA / Architect (not reached successfully):** Same `temperature=0.2` and `gpt-5-mini`; user prompts would include upstream JSON (planner output empty due to Planner failure, so downstream calls still fail on temperature before producing artifacts).

**Where `temperature=0.2` is set:** `LLMAgent.execute` uses `float(context.config.get("temperature", 0.2))` when building `LLMRequest`.

---

## Correlation with run `6be05966-de8d-4125-864c-5a85f801fd74`

| Original JSON signal | Explained by this failure |
|----------------------|---------------------------|
| `runtime_ms: 54296` | 3 agents × retries × backoff (~15–18s per agent) |
| `total_tokens: 0` | 400 before completion; no usage recorded |
| `agent_usage: {}` | No successful `LLMUsageModel` write |
| `schema_validation_ok: false` | No `output_payload` |
| `artifacts: ["consultation_package"]` only | Finalize without agent artifacts |
| Identical scores on CRM / hospital pilot | Same temperature error on every scenario |

---

## Recommended remediation (configuration only — no code change in this sprint)

| Option | Action |
|--------|--------|
| **A** | Set `OPENAI_MODEL=gpt-4o-mini` (supports `temperature=0.2`) in `.env` |
| **B** | Keep `gpt-5-mini` but omit/non-override temperature (requires a future code change to skip `temperature` for that model family) |
| **C** | Set run `config.temperature=1` if the execution engine passes run config into `AgentContext` |

**Fastest unblock for re-gate:** use **`gpt-4o-mini`** or **`gpt-4o`** (already compatible with current `temperature=0.2` default).

---

## Inspection limits

- Run ID `6be05966-de8d-4125-864c-5a85f801fd74` rows lived in **ephemeral in-memory SQLite** inside `run_openai_validation_gate.py`; they cannot be queried after the process exits.
- This document’s agent errors and stack trace come from a **controlled replay** of the same inputs, which is sufficient to identify the **exact runtime failure** for that run.

---

*End of runtime failure analysis.*
