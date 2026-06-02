# CONSULTAI Prompt Execution Flow

**Status:** Implemented (Sprint 2)  
**Code:** `backend/app/agents/prompts/`  
**Templates:** [`prompt_templates/`](../prompt_templates/)  
**Design:** [PROMPT_ARCHITECTURE.md](./PROMPT_ARCHITECTURE.md)

---

## 1. End-to-end pipeline

```mermaid
flowchart TB
    RC[run.config]
    MAN[manifest.yaml]
    RC --> RESOLVE[resolve_template_id]
    MAN --> RESOLVE
    RESOLVE --> LOAD[PromptLoader.load]
    FILES[prompt_templates/*.md] --> LOAD
    LOAD --> RENDER[PromptRenderer.render]
    CTX[AgentContext] --> RENDER
    RENDER --> LLM[LLMAgent.execute]
    LLM --> CLIENT[LLMClient]
    CLIENT --> VAL[Pydantic schema validate]
    VAL --> ART[Stub artifact builders]
    ART --> DB[agent_artifacts + llm_usage]
```

| Step | Component | Output |
|------|-----------|--------|
| 1 | `run.config` + `manifest.yaml` | `template_id` (e.g. `planner_v1`) |
| 2 | `PromptLoader` | `PromptTemplate` (system + jinja user) |
| 3 | `PromptRenderer` | `RenderedPrompt` |
| 4 | `LLMClient` | JSON string + `UsageRecord` |
| 5 | Pydantic | Validated `output` dict |
| 6 | Stub builders | Artifact payloads (markdown + structured) |

---

## 2. Loader architecture

### 2.1 Modules

| File | Class | Responsibility |
|------|-------|----------------|
| `models.py` | `PromptMetadata`, `PromptTemplate`, `RenderedPrompt` | Data contracts |
| `loader.py` | `PromptLoader` | Parse markdown, resolve versions, cache |
| `renderer.py` | `PromptRenderer` | Sandboxed Jinja2 render |

### 2.2 Template file parsing

1. **YAML frontmatter** between `---` delimiters → `PromptMetadata`
2. **System Prompt** section → plain text for LLM `system` role
3. **User Prompt Template** section → Jinja inside ` ```jinja ` fence

Validation rules:

- `template_id` must match filename (`planner_v1.md`)
- `agent_type` must match requested `AgentType`
- `template_id` format: `{name}_v{N}` (regex validated)
- Non-empty system and user template bodies

### 2.3 Caching

In-memory cache keyed by `template_id` + file `mtime`. Reload automatically when template file changes on disk.

`get_prompt_loader()` returns a process-singleton `PromptLoader`.

---

## 3. Version selection

Priority (highest first):

| Priority | Source | Example |
|----------|--------|---------|
| 1 | `config.prompt_versions` | `{"planner": "planner_v2"}` |
| 2 | `config.prompt_experiment` | A/B bucket (below) |
| 3 | `config.prompt_profile` | `manifest.profiles.enterprise` |
| 4 | `manifest.defaults` | `planner_v1` |

### 3.1 A/B experimentation (future-ready)

```json
{
  "prompt_experiment": {
    "planner": {
      "variant_a": "planner_v1",
      "variant_b": "planner_v2",
      "percent_b": 30,
      "bucket_key": "optional-override"
    }
  },
  "run_id": "uuid-used-for-bucket"
}
```

Bucket selection: `sha256(bucket_key or run_id) % 100 < percent_b` → variant B, else A. **Deterministic per run** for reproducibility.

### 3.2 Profile-based overrides

```yaml
# manifest.yaml
profiles:
  enterprise_strict:
    cto_review: cto_v2
```

```json
{ "prompt_profile": "enterprise_strict" }
```

---

## 4. Rendering pipeline

### 4.1 Jinja context

Built from `AgentContext`:

| Variable | Source |
|----------|--------|
| `title`, `product_idea`, `run_id`, … | Direct fields |
| `config` | JSON-formatted run config |
| `planner`, `business_analyst`, … | `upstream_outputs` keys (JSON formatted) |
| `upstream_outputs` | Full upstream blob |

Missing upstream keys render as **empty string** (no `StrictUndefined` failures for optional sections).

### 4.2 Safety

- `SandboxedEnvironment` — no arbitrary Python in templates
- `StrictUndefined` only for unknown template variables (typos fail fast)
- `PromptRenderError` on render failures

---

## 5. LLMAgent integration

```python
template = loader.load(agent_type, config=context.config)
rendered = renderer.render(template, context)
response = client.complete(LLMRequest(
    system_prompt=rendered.system_prompt,
    user_prompt=rendered.user_prompt,
    ...
))
validated = output_schema.model_validate(json.loads(response.content))
```

**No inline prompt strings** remain in `llm_agent.py`.

Stub execution mode (`AGENT_EXECUTION_MODE=stub`) bypasses prompts and uses `stub_factory` directly.

Metadata passed to `StubLLMClient` includes `template_id` and `template_version` for audit.

---

## 6. Error handling

| Exception | When |
|-----------|------|
| `PromptTemplateNotFoundError` | Missing file or manifest entry |
| `PromptTemplateInvalidError` | Bad frontmatter, sections, JSON from LLM, schema fail |
| `PromptRenderError` | Jinja render error |

Engine agent retry logic treats transient LLM errors separately; validation errors fail the agent node.

---

## 7. Prompt lifecycle

```mermaid
stateDiagram-v2
    [*] --> Draft: Edit prompt_templates/*.md
    Draft --> Review: PR + checklist
    Review --> Staging: manifest default unchanged or profile
    Staging --> Prod: Promote manifest default
    Prod --> Draft: New *_v2 file
```

| Stage | Action |
|-------|--------|
| Author | Edit markdown in `prompt_templates/` |
| Version | Bump frontmatter `version`; new file for breaking changes |
| Test | `pytest tests/test_prompt_loader.py` |
| Deploy | Ship templates with app; no code change if same `template_id` |
| Experiment | `prompt_experiment` or `prompt_profile` in run config |
| Rollback | Point manifest default to previous `template_id` |

---

## 8. Configuration

| Env / setting | Purpose |
|---------------|---------|
| `PROMPT_TEMPLATES_DIR` | Override template root (optional) |
| `settings.prompt_templates_dir` | Same via Pydantic settings |
| `run.config.prompt_versions` | Per-run template override |
| `run.config.prompt_profile` | Manifest profile name |
| `run.config.prompt_experiment` | A/B variant selection |

---

## 9. Testing

| Test file | Coverage |
|-----------|----------|
| `tests/test_prompt_loader.py` | Load, manifest, override, render, cache, A/B, LLMAgent integration |

Run:

```bash
cd backend && pytest tests/test_prompt_loader.py -v
```

---

## 10. Success criteria (Sprint 2)

- [x] Templates loaded from `prompt_templates/`
- [x] Frontmatter + system + jinja user sections parsed
- [x] `AgentContext` rendering with upstream JSON
- [x] Manifest + `prompt_versions` + profile + experiment resolution
- [x] `LLMAgent` uses loader/renderer only
- [x] Schema validation and usage/artifacts unchanged
- [x] No hardcoded prompts in `llm_agent.py`

---

*Next: per-agent `planner_v2` prompts; snapshot golden tests; workspace-level `prompt_profile` in DB.*
