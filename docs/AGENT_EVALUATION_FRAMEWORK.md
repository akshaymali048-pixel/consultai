# CONSULTAI Agent Evaluation Framework

**Status:** Sprint 3 (Discovery agents)  
**Scope:** Planner, Business Analyst, System Architect  
**Code:** `backend/app/agents/evaluation/quality.py`  
**Demo data:** [DEMO_SCENARIOS.md](./DEMO_SCENARIOS.md)

---

## 1. Purpose

Define how ConsultAI measures **LLM output quality** before expanding real LLM logic to Backend, Frontend, QA, PM, and CTO agents. Evaluation spans automated checks (CI), manual review (staging), and optional live LLM golden runs.

---

## 2. Evaluation layers

| Layer | When | Owner |
|-------|------|-------|
| **L1 Schema** | Every run | Pydantic validation in `LLMAgent` |
| **L2 Programmatic** | CI (`quality.py`) | Engineering |
| **L3 Artifact** | CI + API | Persistence checks |
| **L4 Human** | Staging / weekly | Product + consulting lead |
| **L5 Live LLM** | Optional `@pytest.mark.llm` | Pre-release |

---

## 3. Planner Agent

### 3.1 Quality metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Classification completeness | 100% | All `project_classification` fields populated |
| Complexity justification | ≥2 drivers | `complexity_assessment.drivers` length |
| Shared context usability | BA can proceed | Non-empty assumptions + technical_constraints |
| Missing info honesty | Specific questions | Not generic placeholders |
| Plan alignment | 10 deliverables scope | `consultation_plan.deliverables` mentions core artifacts |

### 3.2 Failure patterns

| Pattern | Signal | Severity |
|---------|--------|----------|
| Premature solutioning | Tech stack in planner JSON | High |
| Empty shared context | Blank assumptions | Critical |
| Generic complexity | Always "medium" | Medium |
| Hallucinated domain | Domain unrelated to idea | High |
| Invalid JSON | Parse failure | Critical |

### 3.3 Hallucination checks

- Domain/industry must be **plausible** for product idea keywords
- Regulatory notes only if idea implies regulated data (health, payments, children)
- Do not invent named third-party integrations unless idea mentions them

### 3.4 Completeness checks (automated)

`evaluate_planner_output()` — see `quality.py`

### 3.5 Consistency checks

- `shared_context.technical_constraints` must not contradict `consultation_plan.constraints`
- Complexity tier must align with driver count (high tier → ≥3 drivers)

### 3.6 Evaluation criteria (human score 1–5)

| Criterion | 5 = Excellent |
|-----------|----------------|
| Classification accuracy | Domain/audience match idea |
| Context utility | BA needs no clarifications |
| Complexity honesty | Effort band believable |
| Missing information | Actionable questions only |

**Pass threshold:** Average ≥4.0, no criterion below 3.

---

## 4. Business Analyst Agent

### 4.1 Quality metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Executive summary | Present | `brd_summary` length ≥ 100 chars |
| Functional requirements | ≥3 | List length |
| Non-functional requirements | ≥2 | Security/performance/availability |
| User stories | ≥3 | Each with acceptance criteria |
| Traceability | Stories reflect planner objectives | Manual / keyword overlap |

### 4.2 Failure patterns

| Pattern | Signal | Severity |
|---------|--------|----------|
| Architecture creep | APIs, tables in BRD | High |
| Orphan stories | No acceptance criteria | High |
| Scope explosion | >20 trivial stories | Medium |
| Ignored planner | Terminology mismatch | Medium |
| Vague NFRs | "System should be fast" only | Medium |

### 4.3 Hallucination checks

- Do not add payment/compliance requirements unless planner or idea implies them
- User story IDs must be unique and sequential
- Stakeholders must match planner `target_audience`

### 4.4 Completeness checks

`evaluate_ba_output(output, planner)`

### 4.5 Consistency checks

- NFRs must cover planner `nfr_hints` where applicable
- Story priorities align with planner complexity (high → more critical stories)

### 4.6 Evaluation criteria (human)

| Criterion | 5 = Excellent |
|-----------|----------------|
| Testability | Criteria are verifiable |
| Coverage | Core journeys from idea represented |
| NFR depth | Security/ops called out when needed |
| Planner alignment | Uses shared vocabulary |

---

## 5. System Architect Agent

### 5.1 Quality metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Architecture overview | Present | Non-empty narrative |
| Technology stack | ≥3 layers | frontend, backend, database |
| Database design | Entity-level description | `database_schema_description` |
| Scalability | Explicit plan | `scalability_plan` |
| Security | ≥2 controls | `security_considerations` list |
| Services | ≥1 | Bounded decomposition |

### 5.2 Failure patterns

| Pattern | Signal | Severity |
|---------|--------|----------|
| Over-microservices | 10 services for MVP | Medium |
| API leakage | REST paths in architect output | Medium (belongs in BE sprint) |
| DB/API mismatch | Services don't match schema | High |
| Missing security | Empty security list for auth systems | High |
| Stack inconsistency | Multiple conflicting databases | Critical |

### 5.3 Hallucination checks

- Tech choices must support BA functional requirements (no fantasy features)
- Do not specify exact cloud spend or instance counts unless asked
- Security controls must be standard patterns (TLS, RBAC, audit log) not vendor-specific unless planner constrains

### 5.4 Completeness checks

`evaluate_architect_output(output, ba)`

### 5.5 Consistency checks

- Services cover major BA capability areas
- Scalability addresses planner NFR hints (latency, availability)
- Tech stack frontend matches architect narrative

### 5.6 Evaluation criteria (human)

| Criterion | 5 = Excellent |
|-----------|----------------|
| Implementability | BE/FE could start from this doc |
| Coherence | Services + DB + stack align |
| Security | Appropriate for domain |
| Proportionality | Complexity matches planner tier |

---

## 6. Cross-agent consistency

| Check | Rule |
|-------|------|
| Terminology | Glossary terms used consistently BA → Architect |
| Scope | No major BA requirement without architectural home |
| Complexity | Architect services count fits planner tier |
| Security | Architect security ⊆ BA NFR security themes |

---

## 7. CI integration

```bash
cd backend
pytest tests/test_discovery_pipeline.py -v
pytest tests/test_discovery_pipeline.py -m llm  # requires API key
python scripts/run_discovery_quality_gate.py   # Sprint 3.5 — all 20 scenarios + reports
```

**Sprint 3.5 gate:** [DISCOVERY_QUALITY_REPORT.md](./DISCOVERY_QUALITY_REPORT.md) · [PROMPT_REFINEMENT_PLAN.md](./PROMPT_REFINEMENT_PLAN.md) · [PHASE2_COST_REPORT.md](./PHASE2_COST_REPORT.md)

Programmatic quality assertions run on every discovery scenario in `DISCOVERY_SCENARIOS`.

---

## 8. When to approve Sprint 4 agents

Expand LLM implementation to Backend, Frontend, QA, PM, CTO only when:

- [ ] 5 demo scenarios pass L1–L3 in CI for 3 consecutive runs
- [ ] Live LLM spot-check (≥2 scenarios) scores human average ≥4.0
- [ ] No critical failure patterns in staging for 1 week
- [ ] Cost per discovery run within budget (workspace dashboard)

---

*See [PROMPT_EXECUTION_FLOW.md](./PROMPT_EXECUTION_FLOW.md) for runtime pipeline.*
