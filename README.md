# ConsultAI

**Turn a product idea into a build-ready consulting package** — requirements, architecture, API design, UX flows, and QA strategy — via orchestrated AI agents with validated outputs, versioned prompts, and per-run cost tracking.

---

## Architecture

```mermaid
flowchart TB
    UI[Next.js UI] --> API[FastAPI]
    API --> PG[(PostgreSQL)]
    API --> RQ[Job Queue]
    RQ --> W[Worker + LangGraph]
    W --> LLM[OpenAI / Google / Stub]
    W --> PG
    API --> Redis[(Redis SSE)]
    Redis --> UI
```

| Component | Role |
|-----------|------|
| **API** | Auth, projects, runs, artifacts, usage |
| **Worker** | Executes LangGraph pipeline per run |
| **PostgreSQL** | Runs, executions, artifacts, LLM usage, jobs |
| **Redis** | Live run events (SSE) |

---

## Agent workflow

```mermaid
flowchart LR
    P[Planner] --> BA[Business Analyst]
    BA --> A[System Architect]
    A --> BE[Backend Lead]
    A --> FE[Frontend Lead]
    A --> QA[QA Lead]
    BE --> PKG[Consultation Package]
    FE --> PKG
    QA --> PKG
```

Discovery agents run in sequence; implementation specialists (Backend, Frontend, QA) run **in parallel** after the architect. Each agent emits schema-validated JSON and persisted artifacts for the next step.

| Graph | Pipeline |
|-------|----------|
| `v2-phase2-discovery` | Planner → BA → Architect |
| `v2-phase2-implementation` | Above + Backend, Frontend, QA → package |

---

## Features

- **Checkpoint recovery** — resume consultations after worker restarts  
- **Prompt versioning** — Markdown templates with strict JSON contracts per agent  
- **Cost tracking** — tokens, USD estimate, and latency per agent execution  
- **Structured outputs** — Pydantic validation before artifacts are saved  
- **Artifact generation** — BRD, architecture, API spec, test matrix, and more  
- **Evaluation gates** — automated discovery and implementation quality checks  

---

## Technology stack

| Layer | Stack |
|-------|--------|
| Frontend | Next.js 15, TypeScript, Tailwind |
| Backend | FastAPI, Pydantic v2, Alembic |
| Database | PostgreSQL |
| Orchestration | LangGraph |
| LLM | OpenAI (validated on `gpt-4o-mini`), provider abstraction |
| Events | Redis (SSE) |

---

## Validation results

Automated gates on real LLM runs (`gpt-4o-mini`):

| Gate | Highlights |
|------|------------|
| **Discovery** | Planner **4.53** · BA **4.39** · Architect **4.39** (avg / 5) |
| **Implementation** | Schema **100%** · artifacts **100%** · specialists **≥ 4.0** |
| **Civil (full pipeline)** | **20k** tokens · **~$0.006** · **~115 s** · checkpoint **PASS** |

Details: [docs/SHOWCASE.md](docs/SHOWCASE.md) · [docs/SPRINT4B_IMPLEMENTATION_REPORT.md](docs/SPRINT4B_IMPLEMENTATION_REPORT.md)

---

## Civil Estimation example

End-to-end scenario: **B2B construction estimation SaaS** — BoQ import, rate libraries, SOC2, tenant isolation, sub-5s recalc.

| Stage | Output |
|-------|--------|
| Plan | B2B SaaS · high complexity · MVP + integrations |
| BRD | 5 user stories with acceptance criteria |
| Architecture | 5 microservices · React / Node / PostgreSQL |
| Backend | REST `/v1` API, domain models, migrations |
| Frontend | Page inventory, flows, component hierarchy |
| QA | Acceptance matrix, functional/security/perf tests |

Narrative: [docs/MANUAL_REVIEW_CIVIL_ESTIMATION.md](docs/MANUAL_REVIEW_CIVIL_ESTIMATION.md)

---

## Documentation

| Doc | Description |
|-----|-------------|
| [docs/SHOWCASE.md](docs/SHOWCASE.md) | Portfolio overview for recruiters & clients |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Deploy API, worker, UI, Postgres, Redis |
| [docs/GITHUB.md](docs/GITHUB.md) | Push to GitHub, CI, GHCR, Render blueprint |
| [docs/RUNBOOK.md](docs/RUNBOOK.md) | Operations — stuck runs, workers, LLM errors |
| [docs/PROJECT_STRUCTURE.md](docs/PROJECT_STRUCTURE.md) | Monorepo layout & what ships to prod |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design & data model |
| [docs/DEVELOPER_GUIDE.md](docs/DEVELOPER_GUIDE.md) | Contributor setup & conventions |

Also: [docs/PROMPT_ARCHITECTURE.md](docs/PROMPT_ARCHITECTURE.md) · [docs/API.md](docs/API.md) · [prompt_templates/](prompt_templates/) · CI: `.github/workflows/ci.yml`

---

## Deploy on GitHub

1. Push this repo to GitHub — follow **[docs/GITHUB.md](docs/GITHUB.md)** (never commit `.env`).
2. CI runs automatically on `main` (tests + frontend build).
3. For a **public URL**, connect the repo to [Render](https://render.com) using [`render.yaml`](render.yaml), or pull images from GHCR (see GITHUB.md).

---

## Installation

**Prerequisites:** Docker, Python 3.11+, Node 20+

```bash
git clone <repository-url>
cd consultai
cp .env.example .env
```

Edit `.env` with database credentials and (optional) `OPENAI_API_KEY` for LLM mode.

```bash
docker compose up -d postgres redis
cd backend && pip install -e ".[dev]" && alembic upgrade head
cd ../frontend && npm install
```

---

## Running locally

**Terminal 1 — API**

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — Worker**

```bash
cd backend
python -m app.worker.main
```

**Terminal 3 — Frontend**

```bash
cd frontend
npm run dev
```

| URL | Service |
|-----|---------|
| http://localhost:3000 | Web UI |
| http://localhost:8000/docs | OpenAPI |

**LLM mode:** set `AGENT_EXECUTION_MODE=llm`, `DEFAULT_LLM_PROVIDER=openai`, and `GRAPH_VERSION=v2-phase2-implementation` in `.env`.

**Stub mode (no API key):** `AGENT_EXECUTION_MODE=stub`

**Validation scripts**

```bash
cd backend
python scripts/run_openai_validation_gate.py
python scripts/run_implementation_validation_gate.py
```

**Tests**

```bash
cd backend && pytest tests -v
```

**Full stack via Docker**

```bash
docker compose up -d
```

---

## Screenshots

| | |
|:---:|:---:|
| ![Dashboard](docs/images/placeholder-dashboard.png) | ![Run progress](docs/images/placeholder-run-sse.png) |
| *Dashboard — projects & runs* | *Live run — SSE agent progress* |
| ![Artifacts](docs/images/placeholder-artifacts.png) | ![Package](docs/images/placeholder-package.png) |
| *Artifacts — BRD, API spec, tests* | *Consultation package export* |

> Replace placeholders under `docs/images/` with your own captures.

---

## Project structure

See [docs/PROJECT_STRUCTURE.md](docs/PROJECT_STRUCTURE.md) for the full layout. Core deploy paths:

```
consultai/
├── backend/           # API + worker (build: docker build -f backend/Dockerfile .)
├── frontend/          # Next.js UI
├── prompt_templates/  # Bundled into backend image
├── docs/              # Deployment, runbook, showcase
├── docker-compose.yml
└── docker-compose.prod.yml
```

`self-evaluating-rag/` is an optional experiment and is **not** part of the ConsultAI deploy.

---

## License

[MIT](LICENSE)
