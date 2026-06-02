# Schema Alignment Report (Sprint 3.7)

**Purpose:** Align OpenAI JSON outputs with Pydantic schemas for discovery agents.  
**Prompt versions:** `planner_v1` / `business_analyst_v1` / `architect_v1` → **v1.2.0** (strict JSON mode)  
**Schemas:** `app.agents.schemas.planner`, `business_analyst`, `system_architect`

---

## Root cause (V2 gate failure)

OpenAI returned **semantically correct** content under **wrong JSON keys** (e.g. `product_title`, nested `businessRequirements`, nested `architecture`). Pydantic validation requires **exact** snake_case keys at the **root** — no aliases, no wrappers.

### Loader truncation (Sprint 3.7 — fixed)

`PromptLoader._extract_system_prompt` previously stopped at the **first** `##` heading after `## System Prompt`, so nested sections (`## STRICT JSON MODE`, `## EXACT JSON STRUCTURE`, etc.) were **never sent** to the model (~157 prompt tokens). The LLM only saw the one-line role blurb and invented its own JSON shape.

**Fix:** Extract system prompt from `## System Prompt` through `## User Prompt Template` (exclusive). Prompt v1.2.0 field tables and examples are now included in the system message.

---

## Planner (`PlannerOutput`)

| Schema field | Prompt instruction (v1.2) | LLM output field (pre-fix) | Mismatch reason |
|--------------|----------------------------|-------------------------------|-----------------|
| `project_classification` | Required root object; table in STRICT JSON MODE | *(missing)* — used flat keys like `product_title` | Model invented top-level keys instead of nested classification object |
| `project_classification.project_type` | Required string inside `project_classification` | Sometimes under wrong parent or omitted | Parent object not created |
| `project_classification.domain` | Required string | `domain` at root or generic `classification` | Alias / wrong nesting |
| `project_classification.target_audience` | Required string | `audience`, `target_users` | Renamed subfield |
| `project_classification.delivery_model` | Required (default `saas`) | Omitted or `deliveryModel` | camelCase alias |
| `complexity_assessment` | Required root object | `complexity`, `complexityAssessment` | Wrapper renamed or flattened |
| `complexity_assessment.tier` | Required | Under wrong key | Parent missing |
| `complexity_assessment.drivers` | Required array (min 2 in v1.1) | `complexity_drivers` at root | Flattened structure |
| `complexity_assessment.estimated_effort_band` | Required string | `effort`, `timeline` | Semantic alias |
| `domain_analysis` | Required root object | Merged into `classification` blob | Skipped dedicated object |
| `domain_analysis.industry` | Required string | `industry` at root | Flattened |
| `domain_analysis.regulatory_notes` | Required array | `regulations`, `compliance` | Renamed |
| `domain_analysis.integration_landscape` | Required array | `integrations` | Shortened key |
| `consultation_plan` | Required root object | `plan`, `consultationPlan` | camelCase / shortened |
| `consultation_plan.objectives` | Required array | Inside `plan.objectives` wrong path | Wrong parent key |
| `consultation_plan.phases` | Required array | Same | Wrong parent |
| `consultation_plan.deliverables` | Required array | Same | Wrong parent |
| `consultation_plan.constraints` | Required array (may be `[]`) | Omitted | Optional treated as skip |
| `shared_context` | Required root object | `context`, `sharedContext` | Renamed wrapper |
| `shared_context.assumptions` | Required array | At root as `assumptions` | Flattened |
| `shared_context.technical_constraints` | Required array | `technicalConstraints`, `constraints` | camelCase / generic |
| `shared_context.nfr_hints` | Required array | `nfr`, `non_functional` | Alias |
| `shared_context.vocabulary` | Required object (may be `{}`) | Omitted | Treated as optional |
| `shared_context.glossary` | Required object (may be `{}`) | Omitted | Treated as optional |
| `missing_information` | Required array | `open_questions`, `questions` | Semantic alias |
| `planning_metadata` | Required object | `metadata`, `meta` | Shortened |

**Example from V2 replay:**

```text
Returned top-level keys: product_title, businessRequirements-style siblings N/A at planner stage
Expected top-level keys: project_classification, complexity_assessment, domain_analysis, ...
Validation: Field required [project_classification], [complexity_assessment], ...
```

---

## Business Analyst (`BusinessAnalystOutput`)

| Schema field | Prompt instruction (v1.2) | LLM output field (pre-fix) | Mismatch reason |
|--------------|----------------------------|-------------------------------|-----------------|
| `brd_summary` | Required root string | `executive_summary`, `summary` | Semantic alias |
| `functional_requirements` | Required string array | Inside `businessRequirements.functional` or `requirements` | Nested wrapper + wrong name |
| `non_functional_requirements` | Required string array | `nfr`, `nonFunctionalRequirements` | camelCase / abbreviation |
| `stakeholder_requirements` | Required string array | `stakeholders` (objects or strings) | Renamed / wrong shape |
| `user_stories` | Required array of objects | `stories`, `userStories`, backlog wrapper | Plural alias / camelCase |
| `user_stories[].id` | Required (e.g. `US-001`) | `story_id`, `storyId` | Per-item rename |
| `user_stories[].title` | Required | Present but parent not `user_stories` | Parent key wrong |
| `user_stories[].description` | Required | Same | Parent key wrong |
| `user_stories[].acceptance_criteria` | Required array per story | `acceptanceCriteria`, `criteria` | camelCase |
| `user_stories[].priority` | Required enum string | Omitted on stories | Default not applied by model |
| `acceptance_criteria_global` | Required array (may be `[]`) | `global_acceptance_criteria` | Word order alias |

**Example from V2 replay:**

```text
Returned: businessRequirements { ... } or similar nested BRD
Expected: brd_summary, functional_requirements, non_functional_requirements, user_stories, ...
Validation: Field required [brd_summary], [functional_requirements], ...
```

---

## System Architect (`SystemArchitectOutput`)

| Schema field | Prompt instruction (v1.2) | LLM output field (pre-fix) | Mismatch reason |
|--------------|----------------------------|-------------------------------|-----------------|
| `architecture_overview` | Required root string | Inside `architecture.overview` or `summary` | Nested under forbidden wrapper |
| `tech_stack` | Required root object (string values) | `technology_stack`, `stack`, `technologies` | Renamed object |
| `tech_stack.frontend` | Required key in map | Nested under `components[]` | Wrong structure |
| `tech_stack.backend` | Required | Same | Wrong structure |
| `tech_stack.database` | Required | Same | Wrong structure |
| `scalability_plan` | Required root string | `scalability`, `scaling` | Shortened |
| `security_considerations` | Required string array | `security`, `security_plan` | Singular / renamed |
| `database_schema_description` | Required root string | `database`, `schema`, `data_model` | Semantic alias |
| `services` | Required array of `{name, responsibility, interfaces}` | `microservices`, `components`, `architecture.components` | Nested component model |
| `services[].name` | Required | `serviceName` | camelCase |
| `services[].responsibility` | Required | `description`, `purpose` | Semantic alias |
| `services[].interfaces` | Required string array | `interface`, `apis` | Singular / alias |
| `infrastructure_recommendations` | Required string array | `infrastructure`, `infra_plan` | Shortened / nested |

**Example from V2 replay:**

```text
Returned: architecture { components: [...], tech_stack: ... }
Expected: architecture_overview, tech_stack, scalability_plan, ... at root
Validation: Field required [architecture_overview], [tech_stack], ...
```

---

## Prompt vs schema gaps (pre–v1.1)

| Issue | Before v1.1 | Fixed in v1.1 |
|-------|-------------|---------------|
| JSON shown as markdown code fence in model output | Possible fence leakage | STRICT JSON: no markdown |
| Schema uses generic `"string"` placeholders | Model invents sibling keys | FORBIDDEN FIELD NAMES table |
| No explicit root key list | Model adds wrappers | Enumerated root keys only |
| Optional fields not marked | Omitted keys | All keys listed as required (empty allowed) |
| BA / Architect nested examples in chat docs | Model nests objects | Explicit “no wrapper” rule |

---

## Sprint 3.7 prompt repair summary

All three templates now include:

1. **STRICT JSON MODE** block (exact user wording requirements).
2. **FORBIDDEN FIELD NAMES** table (alias → correct key).
3. **EXACT JSON STRUCTURE** copy matching Pydantic 1:1.
4. **Field reference** table with required flags.
5. Version bump to **1.2.0** in frontmatter.

**Loader fix (required for prompts to take effect):** `backend/app/agents/prompts/loader.py` — system prompt now runs through `## User Prompt Template`, not the first nested `##`.

No changes to Pydantic schemas, workflows, queues, checkpoints, SSE, or cost tracking.

---

## Success criteria mapping

| Criterion | Validated by |
|-----------|--------------|
| Planner validation ≥ 95% | `run_schema_debug.py` → [SCHEMA_DEBUG_REPORT.md](./SCHEMA_DEBUG_REPORT.md) |
| BA validation ≥ 95% | Same |
| Architect validation ≥ 95% | Same |
| Artifacts / tokens / cost | Full gate after debug pass |

---

*Post-repair debug (2026-06-01): **100%** schema validation on Food Delivery, Hospital Management, CRM SaaS — see [SCHEMA_DEBUG_REPORT.md](./SCHEMA_DEBUG_REPORT.md).*
