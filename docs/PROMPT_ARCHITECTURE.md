# CONSULTAI Prompt Architecture

**Status:** Implemented (templates v1 + `backend/app/agents/prompts/`)  
**Scope:** Phase 2 eight-agent pipeline  
**Template directory:** [`prompt_templates/`](../prompt_templates/)  
**Related:** [AGENT_DESIGN.md](./AGENT_DESIGN.md), [LLM_PROVIDER_ARCHITECTURE.md](./LLM_PROVIDER_ARCHITECTURE.md)

---

## 1. Purpose

ConsultAI prompts are **versioned product assets**, not string literals in Python. Separating prompts from code enables:

| Benefit | How |
|---------|-----|
| Quality iteration | Edit markdown without redeploying agent logic |
| A/B testing | Run config selects `prompt_version` per agent |
| Auditability | Git history on prompt changes |
| Role clarity | Each file documents objectives, constraints, and evaluation |
| Schema alignment | Output format sections mirror Pydantic models in `backend/app/agents/schemas/` |

**Out of scope (this document):** LLM client calls, token budgeting, streaming — see [LLM_PROVIDER_ARCHITECTURE.md](./LLM_PROVIDER_ARCHITECTURE.md).

---

## 2. Directory layout

```
consultai/
├── prompt_templates/           # Versioned prompts (source of truth)
│   ├── README.md               # Quick index + editing rules
│   ├── manifest.yaml           # Registry of active template versions
│   ├── planner_v1.md
│   ├── business_analyst_v1.md
│   ├── architect_v1.md         # → AgentType.SYSTEM_ARCHITECT
│   ├── backend_v1.md           # → AgentType.BACKEND_LEAD
│   ├── frontend_v1.md          # → AgentType.FRONTEND_LEAD
│   ├── qa_v1.md                # → AgentType.QA_LEAD
│   ├── pm_v1.md                # → AgentType.PROJECT_MANAGER
│   └── cto_v1.md               # → AgentType.CTO_REVIEW
├── backend/app/agents/schemas/ # Pydantic validation (code)
└── docs/PROMPT_ARCHITECTURE.md   # This file
```

**Rule:** Code imports schemas from `schemas/`; future `PromptLoader` reads from `prompt_templates/`. Never duplicate JSON schema definitions in Python strings.

---

## 3. Template file format

Each `*_vN.md` file uses **YAML frontmatter** + structured sections:

```yaml
---
agent_type: planner          # matches AgentType enum value
template_id: planner_v1
version: "1.0.0"
schema_ref: app.agents.schemas.planner.PlannerOutput
artifacts:
  - consultation_plan
  - shared_context
---
```

| Section | Purpose |
|---------|---------|
| **System Prompt** | Stable instructions sent as LLM `system` role |
| **Role Definition** | Persona and seniority |
| **Objectives** | What success looks like |
| **Constraints** | Hard rules (no hallucination, JSON-only, etc.) |
| **Required Output Format** | JSON shape aligned with Pydantic |
| **Quality Checklist** | Self-check before responding |
| **Failure Modes** | Known bad outcomes to avoid |
| **Evaluation Criteria** | How humans/automation score the output |
| **User Prompt Template** | Jinja2 body with runtime variables |

---

## 4. Versioning strategy

### 4.1 Naming

| Pattern | Example | When to bump |
|---------|---------|--------------|
| `{agent}_v1.md` | `planner_v1.md` | Initial release |
| `{agent}_v2.md` | `planner_v2.md` | Breaking output or major behavior change |
| Minor edits within v1 | Same filename | Clarifications that don’t break JSON contract |

**Semantic version in frontmatter** (`version: "1.0.1"`) tracks minor edits; filename bumps on breaking changes.

### 4.2 Resolution order (future loader)

```mermaid
flowchart TD
    A[Agent execution] --> B{run.config.prompt_versions?}
    B -->|yes| C["prompt_versions[agent_type]"]
    B -->|no| D{workspace default?}
    D -->|yes| E[workspace.prompt_profile]
    D -->|no| F[manifest.yaml default]
    C --> G[Load prompt_templates/{id}.md]
    E --> G
    F --> G
```

| Priority | Source | Example |
|----------|--------|---------|
| 1 | `consultation_runs.config.prompt_versions` | `{"planner": "planner_v2"}` |
| 2 | Workspace profile (Phase 3) | `enterprise_strict` |
| 3 | `manifest.yaml` | `defaults.planner: planner_v1` |
| 4 | Hardcoded fallback | `planner_v1` |

### 4.3 `manifest.yaml`

Central registry — no logic, only pointers:

```yaml
defaults:
  planner: planner_v1
  business_analyst: business_analyst_v1
  system_architect: architect_v1
  backend_lead: backend_v1
  frontend_lead: frontend_v1
  qa_lead: qa_v1
  project_manager: pm_v1
  cto_review: cto_v1
profiles:
  strict_enterprise:
    cto_review: cto_v2   # future
```

### 4.4 Planned loader API (not implemented)

```python
# Future: backend/app/agents/prompts/loader.py

class PromptTemplate:
    agent_type: str
    template_id: str
    version: str
    system_prompt: str
    user_prompt_template: str  # Jinja2 source

class PromptLoader:
    def load(self, agent_type: AgentType, *, version: str | None = None) -> PromptTemplate: ...
    def render_user_prompt(self, template: PromptTemplate, context: dict) -> str: ...
```

| Concern | Design |
|---------|--------|
| Caching | LRU cache by `(template_id, mtime)` |
| Validation | Fail fast if frontmatter `agent_type` mismatches request |
| Testing | Snapshot tests: render with fixture context → golden file |
| Security | Jinja2 `SandboxedEnvironment`; no arbitrary filters |

---

## 5. Runtime variables (Jinja2)

Available in **User Prompt Template** sections:

| Variable | Source | Used by |
|----------|--------|---------|
| `{{ title }}` | Project title | All |
| `{{ product_idea }}` | Project idea | All |
| `{{ planner }}` | `upstream_outputs.planner` | BA onward |
| `{{ business_analyst }}` | BA output | Architect, specialists, PM, CTO |
| `{{ system_architect }}` | Architect output | Specialists, PM, CTO |
| `{{ backend_lead }}` | BE output | PM, CTO |
| `{{ frontend_lead }}` | FE output | PM, CTO |
| `{{ qa_lead }}` | QA output | PM, CTO |
| `{{ project_manager }}` | PM output | CTO |
| `{{ config }}` | Run config | All (optional depth limits) |

**Token discipline:** Loader may truncate upstream JSON using `config.max_upstream_tokens` before render (future).

---

## 6. Agent prompt specifications (v1)

Full text lives in template files. Summary tables below link to files.

| Agent | Template file | Schema |
|-------|---------------|--------|
| Planner | [planner_v1.md](../prompt_templates/planner_v1.md) | `PlannerOutput` |
| Business Analyst | [business_analyst_v1.md](../prompt_templates/business_analyst_v1.md) | `BusinessAnalystOutput` |
| System Architect | [architect_v1.md](../prompt_templates/architect_v1.md) | `SystemArchitectOutput` |
| Backend Lead | [backend_v1.md](../prompt_templates/backend_v1.md) | `BackendLeadOutput` |
| Frontend Lead | [frontend_v1.md](../prompt_templates/frontend_v1.md) | `FrontendLeadOutput` |
| QA Lead | [qa_v1.md](../prompt_templates/qa_v1.md) | `QALeadOutput` |
| Project Manager | [pm_v1.md](../prompt_templates/pm_v1.md) | `ProjectManagerOutput` |
| CTO Review | [cto_v1.md](../prompt_templates/cto_v1.md) | `CTOReviewOutput` |

---

## 7. Per-agent summary (v1)

### 7.1 Planner

| Item | Summary |
|------|---------|
| **System prompt** | Elite engagement lead; classify and plan only |
| **Role** | Principal consultant / discovery lead |
| **Objectives** | Classification, complexity, shared context, consultation plan |
| **Constraints** | No solution design; JSON only; flag unknowns |
| **Output** | `PlannerOutput` — see template |
| **Quality** | Downstream agents can execute without clarifications |
| **Failures** | Over-scoping, tech prescriptions, vague context |
| **Evaluation** | Completeness of `shared_context`; actionable `missing_information` |

### 7.2 Business Analyst

| Item | Summary |
|------|---------|
| **System prompt** | Senior BA; requirements and stories from planner context |
| **Role** | Business analyst |
| **Objectives** | BRD, NFRs, user stories, acceptance criteria |
| **Constraints** | Must use planner `shared_context`; no architecture |
| **Output** | `BusinessAnalystOutput` |
| **Quality** | Testable stories; prioritized backlog |
| **Failures** | Orphan requirements; missing NFRs |
| **Evaluation** | Story–criteria traceability; stakeholder coverage |

### 7.3 System Architect

| Item | Summary |
|------|---------|
| **System prompt** | Principal architect; technical design from BA + planner |
| **Role** | System architect |
| **Objectives** | Architecture doc, DB design, infrastructure plan |
| **Constraints** | Align with planner constraints; no sprint planning |
| **Output** | `SystemArchitectOutput` + infrastructure artifact |
| **Quality** | Coherent services; realistic stack |
| **Failures** | Over-engineering; DB/API mismatch |
| **Evaluation** | Specialist agents can derive APIs/UI without guesswork |

### 7.4 Backend Lead

| Item | Summary |
|------|---------|
| **System prompt** | Staff backend engineer; API and service design |
| **Role** | Backend technical lead |
| **Objectives** | API spec, service boundaries, auth, data flows |
| **Constraints** | Parallel-safe; no UI design |
| **Output** | `BackendLeadOutput` |
| **Quality** | REST consistency; auth documented |
| **Failures** | Endpoints without data model alignment |
| **Evaluation** | Frontend/QA can consume API spec directly |

### 7.5 Frontend Lead

| Item | Summary |
|------|---------|
| **System prompt** | Staff frontend architect; UX and component design |
| **Role** | Frontend technical lead |
| **Objectives** | UX flows, screen hierarchy, component architecture |
| **Constraints** | Parallel-safe; align with stories not invent scope |
| **Output** | `FrontendLeadOutput` |
| **Quality** | Clear navigation; state strategy justified |
| **Failures** | Screens without story mapping |
| **Evaluation** | Implementable component tree |

### 7.6 QA Lead

| Item | Summary |
|------|---------|
| **System prompt** | Principal QA; risk-based test strategy |
| **Role** | QA lead |
| **Objectives** | Test strategy, risk matrix, test cases |
| **Constraints** | Parallel-safe; cover NFR/security |
| **Output** | `QALeadOutput` |
| **Quality** | Edge cases; severity–likelihood grid |
| **Failures** | Shallow happy-path-only cases |
| **Evaluation** | Critical paths have test cases |

### 7.7 Project Manager

| Item | Summary |
|------|---------|
| **System prompt** | Senior PM; synthesis and delivery planning |
| **Role** | Project manager |
| **Objectives** | Sprint plan, timeline, resource estimates |
| **Constraints** | Acknowledge upstream gaps explicitly |
| **Output** | `ProjectManagerOutput` |
| **Quality** | Realistic estimates tied to complexity tier |
| **Failures** | Fantasy timelines; ignored failed specialists |
| **Evaluation** | Dependencies match architecture scope |

### 7.8 CTO Review

| Item | Summary |
|------|---------|
| **System prompt** | CTO; adversarial cross-artifact review |
| **Role** | Chief technology officer |
| **Objectives** | Contradictions, gaps, risks, recommendations |
| **Constraints** | Evidence-based; no rewrites of full artifacts |
| **Output** | `CTOReviewOutput` |
| **Quality** | Actionable findings with severity |
| **Failures** | Rubber-stamp approval; nitpicking without impact |
| **Evaluation** | `overall_readiness` matches finding severity |

---

## 8. Quality governance

### 8.1 Editing workflow

1. Edit template in `prompt_templates/`.
2. Bump `version` in frontmatter (patch/minor per semver rules).
3. Run prompt snapshot tests (future) and manual review checklist in file.
4. Update `manifest.yaml` only when changing default `template_id`.
5. Document rationale in PR description (not in code comments).

### 8.2 Prompt review checklist (all agents)

- [ ] Output JSON matches `schema_ref` field names exactly
- [ ] Constraints forbid scope creep into other agents’ domains
- [ ] User template includes all required upstream variables
- [ ] Failure modes addressed in system or constraints section
- [ ] No provider-specific tokens (portable across OpenAI/Anthropic/Gemini)
- [ ] No PII logging instructions in prompts

### 8.3 Evaluation pipeline (future)

| Stage | Method |
|-------|--------|
| CI | Render templates with fixture JSON; snapshot diff |
| Staging | Run 5 golden product ideas; human score 1–5 per evaluation criteria |
| Production | Monitor validation failure rate per `agent_type` |

---

## 9. Integration map (when LLM logic ships)

```mermaid
sequenceDiagram
    participant Engine
    participant LLMAgent
    participant Loader as PromptLoader
    participant Files as prompt_templates/
    participant Client as LLMClient

    Engine->>LLMAgent: execute(context)
    LLMAgent->>Loader: load(agent_type, version)
    Loader->>Files: read planner_v1.md
    Loader-->>LLMAgent: PromptTemplate
    LLMAgent->>Loader: render_user_prompt(context)
    LLMAgent->>Client: complete(system, user)
```

`LLMAgent` today uses inline strings — migration path:

1. Implement `PromptLoader` (read-only).
2. Replace inline `system_prompt` with `template.system_prompt`.
3. Add `config.prompt_versions` to run start API schema.
4. Deprecate inline prompts in `llm_agent.py`.

---

## 10. Manifest and changelog

| template_id | version | Date | Notes |
|-------------|---------|------|-------|
| planner_v1 | 1.0.0 | 2026-06-01 | Initial Phase 2 |
| business_analyst_v1 | 1.0.0 | 2026-06-01 | Initial |
| architect_v1 | 1.0.0 | 2026-06-01 | Initial |
| backend_v1 | 1.0.0 | 2026-06-01 | Initial |
| frontend_v1 | 1.0.0 | 2026-06-01 | Initial |
| qa_v1 | 1.0.0 | 2026-06-01 | Initial |
| pm_v1 | 1.0.0 | 2026-06-01 | Initial |
| cto_v1 | 1.0.0 | 2026-06-01 | Initial |

---

*Prompt templates are authoritative for wording; Pydantic schemas are authoritative for structure. On conflict, update templates first, then align schemas in a separate ADR if the contract changes.*
