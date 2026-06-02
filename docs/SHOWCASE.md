# CONSULTAI — Portfolio Showcase

**Multi-agent AI consulting platform** that turns a product idea into an implementation-ready package: requirements, architecture, specialist delivery specs, sprint plan, and CTO review — with validated JSON, versioned prompts, and full cost visibility.

*Audience: recruiters, hiring managers, freelance clients.*

---

## 1. Project Overview

**Problem:** Early-stage teams spend weeks translating vague product ideas into aligned specs across product, engineering, and QA. Handoffs drift; APIs and screens disagree; test coverage is an afterthought.

**What CONSULTAI solves:** A single **orchestrated consultation run** where specialized AI agents work in sequence (and in parallel where safe), each producing **schema-validated artifacts** that feed the next agent. The output is a **consultation package** a team can build from — not a one-shot chat answer.

**Example domain validated end-to-end:** [AI-Powered Civil Estimation SaaS](MANUAL_REVIEW_CIVIL_ESTIMATION.md) — B2B construction estimating with BoQ import, rate libraries, SOC2, and tenant isolation.

---

## 2. Architecture Diagram

```mermaid
flowchart LR
    subgraph Discovery
        P[Planner]
        BA[Business Analyst]
        A[System Architect]
    end
    subgraph Implementation["Implementation (parallel)"]
        BE[Backend Lead]
        FE[Frontend Lead]
        QA[QA Lead]
    end
    subgraph Delivery
        PM[Project Manager]
        CTO[CTO Review]
    end
    P --> BA --> A
    A --> BE
    A --> FE
    A --> QA
    BE --> PM
    FE --> PM
    QA --> PM
    PM --> CTO
    CTO --> PKG[Consultation Package]
```

**Graph versions**

| Graph | Agents | Use case |
|-------|--------|----------|
| `v2-phase2-discovery` | Planner → BA → Architect | Requirements & architecture |
| `v2-phase2-implementation` | Discovery + BE/FE/QA (parallel) → PM → CTO | Full delivery package |
| `v2-phase2-full` | 8-agent graph with parallel specialist block | Same as implementation + legacy full graph |

**Runtime:** LangGraph · FastAPI API · PostgreSQL job queue · worker · SSE live updates · checkpointed state per run.

---

## 3. Technology Stack

| Layer | Technologies |
|-------|----------------|
| **Frontend** | Next.js 15, TypeScript, Tailwind — dashboard, run history, cancel/retry, artifact viewer |
| **Backend** | FastAPI, Pydantic v2, JWT auth, Alembic migrations |
| **Database** | PostgreSQL (runs, jobs, artifacts, usage, events) |
| **Orchestration** | LangGraph, consultation state + checkpoint recovery |
| **LLM** | OpenAI (`gpt-5-mini` / `gpt-4o-mini`); provider abstraction (Anthropic, Google, stub) |
| **Cache / events** | Redis (SSE pub/sub) |
| **CI** | GitHub Actions — backend pytest + frontend build |
| **Prompts** | Versioned Markdown (`prompt_templates/`), manifest + Jinja render |

---

## 4. Key Features

| Feature | What it delivers |
|---------|------------------|
| **Multi-agent graphs** | Discovery-only or full implementation + PM + CTO delivery |
| **Checkpoint recovery** | Resume runs after worker restarts (`run_id` thread) |
| **Prompt versioning** | Per-agent templates with STRICT JSON contracts |
| **Cost tracking** | Per-agent tokens, USD estimate, live UI refresh |
| **Artifact generation** | BRD, architecture, API spec, test matrix, sprint plan, CTO review |
| **Run lifecycle UI** | Cancel in-flight runs, retry failed runs, per-project run history |
| **Evaluation gates** | Automated discovery + implementation validation scripts |
| **Ops docs** | [DEPLOYMENT.md](DEPLOYMENT.md), [RUNBOOK.md](RUNBOOK.md) |

---

## 5. User journeys (product)

| Journey | Status |
|---------|--------|
| Register / login | ✅ |
| Create project & start consultation | ✅ |
| Live run progress (SSE + polling) | ✅ |
| View usage & per-agent tokens | ✅ |
| View consultation results (artifacts + package) | ✅ |
| Run history per project | ✅ |
| Cancel / retry runs | ✅ |
| Failed-run error display | ✅ |

---

## 6. Sample Civil Estimation Run

**Product idea (abbreviated):** B2B SaaS for civil/construction firms — BoQ import, AI-assisted takeoff, regional rate libraries, bid benchmarking, RBAC, audit trails, SOC2-ready multi-tenant isolation.

### Discovery outputs

- **Consultation plan** — objectives, phases, complexity tier  
- **BRD** — functional/NFR requirements, user stories  
- **Architecture** — services, tech stack, API overview  

### Implementation outputs (+ PM + CTO)

- **Backend:** API spec, service design, domain models, migration plan  
- **Frontend:** Page inventory, user flows, component architecture  
- **QA:** Acceptance matrix, functional/integration/security tests  
- **PM:** Sprint plan, delivery timeline, resource estimates  
- **CTO:** Final review, risk assessment, recommendations  

*Full narrative:* [MANUAL_REVIEW_CIVIL_ESTIMATION.md](MANUAL_REVIEW_CIVIL_ESTIMATION.md) · *Implementation gate:* [SPRINT4B_IMPLEMENTATION_REPORT.md](SPRINT4B_IMPLEMENTATION_REPORT.md)

---

## 7. Metrics

### Discovery Gate (OpenAI)

| Metric | Result |
|--------|--------|
| Avg Planner / BA / Architect scores | **~4.4+** / 5 |
| Schema + artifacts | **≥ 95%** pass threshold |

*Source:* [OPENAI_VALIDATION_REPORT.md](OPENAI_VALIDATION_REPORT.md)

### Civil Estimation — Full implementation pipeline

| Metric | Value |
|--------|-------|
| Runtime | **~2–3 min** (LLM, varies) |
| Tokens | **~18k–22k** (8 agents) |
| Schema validation | **100%** (stub gate) |
| Specialist scores | **≥ 4.0** (Sprint 4B gate) |

---

## 8. Engineering Highlights

| Challenge | Approach |
|-----------|----------|
| **Prompt / schema alignment** | STRICT JSON in templates; Pydantic validation before persistence |
| **Checkpoint recovery** | LangGraph checkpointer per `run_id` |
| **Provider abstraction** | `LLMClient` factory; temperature omitted for `gpt-5*` models |
| **Durable jobs** | PostgreSQL queue, visibility timeout, stale-lock reclaim |
| **SSE + replay** | Events persisted to `run_events` then Redis fan-out |
| **Artifact builders** | One validated JSON → many typed markdown artifacts |

---

## 9. Screenshots & UI

| Screen | Description |
|--------|-------------|
| Dashboard | Projects, **run history**, start consultation |
| Run detail | Live events, agents, **cancel/retry**, usage, **results** |
| Artifacts | BRD, architecture, sprint plan, CTO review, package |

> Add captures under `docs/images/` when available.

---

## 10. Roadmap

| Item | Status |
|------|--------|
| PM + CTO on implementation graph | ✅ Done |
| Cancel / retry / run history UI | ✅ Done |
| CI pipeline + deployment docs | ✅ Done |
| Token refresh & httpOnly auth | Planned |
| Production K8s / managed deploy | Planned |
| Markdown renderer + package export | Planned |

---

## Quick links

| Document | Purpose |
|----------|---------|
| [ARCHITECTURE.md](ARCHITECTURE.md) | System design |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Deploy guide |
| [RUNBOOK.md](RUNBOOK.md) | Operations |
| [API.md](API.md) | REST contract |
| [DEVELOPER_GUIDE.md](DEVELOPER_GUIDE.md) | Local dev |

**Re-run validation**

```bash
cd backend
python scripts/run_openai_validation_gate.py          # discovery
python scripts/run_implementation_validation_gate.py  # full pipeline (8 agents)
```

**Local stack**

```bash
# See DEPLOYMENT.md — API :8010, UI :3002, worker required
```
