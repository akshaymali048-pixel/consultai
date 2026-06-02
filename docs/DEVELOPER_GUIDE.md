# CONSULTAI Developer Guide (Phase 1 + 1.5)

**Audience:** Junior developers maintaining the foundation and production hardening layer.  
**Workspace root:** `c:\Users\Akshay\.cursor\projects\C-Users-Akshay-AppData-Local-Temp-cf68cf53-6b70-47b6-b416-5b888958991f`

This guide explains **why each major file exists**, **who calls it**, **what it calls**, and how **HTTP**, **database**, and **agent** flows move through the system. Phase 1 uses **stub agents** (no real LLM yet). **Phase 1.5** adds durable jobs, cancellation, checkpointing, real SSE, failure recovery tests, and LLM cost tracking (stub costs = $0).

**Phase 1.5 design docs:** [PHASE1_5_DESIGN.md](./PHASE1_5_DESIGN.md), [PHASE1_5_RISK_REGISTER.md](./PHASE1_5_RISK_REGISTER.md), [PHASE1_5_ARCHITECTURE_REVIEW.md](./PHASE1_5_ARCHITECTURE_REVIEW.md), [COST_TRACKING_DESIGN.md](./COST_TRACKING_DESIGN.md). **ADRs:** `0010`–`0018`.

---

## Table of contents

1. [Big picture](#1-big-picture)
2. [Repository map](#2-repository-map)
3. [End-to-end flows](#3-end-to-end-flows)
4. [Layer rules (clean architecture)](#4-layer-rules-clean-architecture)
5. [Root & infrastructure config](#5-root--infrastructure-config)
6. [Backend — config & domain](#6-backend--config--domain)
7. [Backend — application (use cases)](#7-backend--application-use-cases)
8. [Backend — infrastructure](#8-backend--infrastructure)
9. [Backend — API (HTTP)](#9-backend--api-http)
10. [Backend — agents & worker](#10-backend--agents--worker)
11. [Database & migrations](#11-database--migrations)
12. [Frontend](#12-frontend)
13. [Tests](#13-tests)
14. [Documentation & ADRs](#14-documentation--adrs)
15. [Junior maintenance playbook](#15-junior-maintenance-playbook)
16. [Glossary](#16-glossary)

---

## 1. Big picture

CONSULTAI is a multi-tenant SaaS app:

| Process | Role |
|---------|------|
| **web** (Next.js) | UI: register, login, create projects, start runs |
| **api** (FastAPI) | REST + SSE; short requests only |
| **worker** (Python) | Polls PostgreSQL `run_jobs`; runs LangGraph with checkpointing |
| **postgres** | Users, workspaces, projects, runs, jobs, events, `llm_usage`, artifacts |
| **redis** | Pub/sub only for live SSE (jobs are **not** in Redis) |

Phase 1 agent pipeline (stub):

```
ingest → business_analyst → system_architect → cto_review → finalize
```

---

## 2. Repository map

```
consultai/
├── .env.example              # Env template (copy to .env)
├── docker-compose.yml        # Local Postgres, Redis, api, worker, web
├── Makefile                  # migrate, test, up shortcuts
├── README.md                 # Quick start
├── docs/
│   ├── ARCHITECTURE.md       # System design (high level)
│   ├── API.md                # REST contract summary
│   ├── DEVELOPER_GUIDE.md    # This file
│   └── adr/                  # Architecture Decision Records
├── backend/
│   ├── app/                  # All Python application code
│   ├── alembic/              # DB migrations
│   └── tests/                # pytest
└── frontend/
    └── src/                  # Next.js App Router
```

**Rule of thumb:** Business rules live in `application/`. HTTP shapes live in `api/schemas/`. SQL lives in `infrastructure/persistence/`. AI pipeline lives in `agents/`.

---

## 3. End-to-end flows

### 3.1 Request flow — user registers

```mermaid
sequenceDiagram
    participant Browser
    participant Next as frontend/src/app/register/page.tsx
    participant API as api/v1/auth.py
    participant Svc as application/auth/service.py
    participant Repo as infrastructure/persistence/repositories.py
    participant DB as PostgreSQL

    Browser->>Next: Submit form
    Next->>API: POST /v1/auth/register
    API->>Svc: AuthService.register()
    Svc->>Repo: UserRepository.create()
    Svc->>Repo: WorkspaceRepository.create()
    Svc->>Repo: RefreshTokenRepository.create()
    Repo->>DB: INSERT users, workspaces, workspace_members, refresh_tokens
    Svc-->>API: tokens + user + workspace
    API-->>Next: JSON 201
    Next->>Browser: saveSession() → redirect /dashboard
```

### 3.2 Request flow — start consultation run

```mermaid
sequenceDiagram
    participant Browser
    participant API as api/v1/runs.py
    participant Svc as application/runs/service.py
    participant Repo as RunRepository
    participant Jobs as infrastructure/jobs/job_repository.py
    participant Worker as worker/main.py
    participant Engine as agents/engine/execution_engine.py
    participant Graph as agents/graph/phase1_graph.py

    Browser->>API: POST /v1/projects/{id}/runs
    API->>Svc: RunService.start_run()
    Svc->>Repo: create_run() + seed agent_executions
    Svc->>Jobs: create_for_run() in same transaction
    API-->>Browser: 202 + run_id
    Worker->>Jobs: claim_next() with visibility timeout
    Worker->>Engine: execute(run_id, job)
    Engine->>Graph: compiled.invoke(state)
    Graph->>Engine: stub agents per node
    Engine->>Repo: update executions + artifacts
```

### 3.3 Database flow — one run

| Step | Table(s) | What happens |
|------|----------|--------------|
| Create project | `projects` | Stores `product_idea`, `workspace_id` |
| Start run | `consultation_runs` | New row, `status=queued` |
| Seed agents | `agent_executions` | 3 rows: BA, architect, CTO — all `pending` |
| Worker starts | `consultation_runs` | `status=running`, `started_at` set |
| Each agent node | `agent_executions` | `running` → `completed`, `output_payload` JSON |
| Each agent node | `agent_artifacts` | BRD, architecture doc, etc. |
| Finish | `consultation_runs` | `status=completed`, `completed_at` set |

### 3.4 Agent flow — inside execution engine

```mermaid
flowchart LR
    A[ingest node] --> B[business_analyst]
    B --> C[system_architect]
    C --> D[cto_review]
    D --> E[finalize]

    B -.-> B1[StubBusinessAnalystAgent]
    C -.-> C1[StubSystemArchitectAgent]
    D -.-> D1[StubCTOReviewAgent]
```

For each agent node the engine:

1. Sets `agent_executions.status = running`
2. Publishes `agent_started` to Redis (SSE clients can listen)
3. Builds `AgentContext` (idea + upstream JSON)
4. Calls stub agent `execute()` → Pydantic-valid output
5. Writes `agent_artifacts` rows
6. Merges output into LangGraph state (`ba_output`, `architect_output`, `cto_output`)
7. Publishes `agent_completed`

---

## 4. Layer rules (clean architecture)

| Layer | Folder | May import | Must NOT import |
|-------|--------|------------|-----------------|
| Domain | `domain/` | stdlib only | FastAPI, SQLAlchemy, Redis |
| Application | `application/` | `domain/`, repos via interfaces | FastAPI request objects |
| Infrastructure | `infrastructure/` | SQLAlchemy, Redis, passlib, jose | FastAPI routes |
| API | `api/` | `application/`, `api/schemas/` | Raw SQL |
| Agents | `agents/` | `domain/`, persistence via engine | HTTP |

**Interview tip:** *"Why separate api and application?"* — So you can test business logic without HTTP and swap FastAPI for CLI/jobs later.

---

## 5. Root & infrastructure config

### `/.env.example`

| | |
|--|--|
| **Why** | Documents every env var for local Docker and bare-metal dev. |
| **Called by** | Developers copy to `.env`; `docker-compose.yml` references it. |
| **Calls** | Nothing (data only). |
| **Request flow** | N/A |
| **DB flow** | `DATABASE_URL` points API/worker at Postgres. |
| **Agent flow** | `AGENT_EXECUTION_MODE=stub` — no LLM keys needed. |
| **Interview** | How do you separate dev/staging/prod config? (env files + secrets manager in prod.) |

### `/docker-compose.yml`

| | |
|--|--|
| **Why** | One command to run Postgres, Redis, API, worker, web together. |
| **Called by** | `docker compose up`; `Makefile` `stack` target. |
| **Calls** | Dockerfiles in `backend/`, `frontend/`. |
| **Request flow** | Browser → `web:3000` → `api:8000`. |
| **DB flow** | `api`/`worker` use `postgres:5432` hostname inside network. |
| **Agent flow** | `worker` container runs `python -m app.worker.main`. |
| **Interview** | Why not run the worker inside the API container? (Scale and failure isolation — see ADR-0002.) |

### `/Makefile`

| | |
|--|--|
| **Why** | Shortcuts so juniors do not memorize long commands. |
| **Called by** | Developers. |
| **Calls** | `docker compose`, `alembic`, `pytest`, `uvicorn`. |
| **Interview** | What is the first command after cloning? (`cp .env.example .env`, `make up`, `make migrate`.) |

### `/README.md`

| | |
|--|--|
| **Why** | Onboarding: install, migrate, run API + worker + frontend. |
| **Called by** | Humans. |
| **Calls** | Links to `docs/`. |

---

## 6. Backend — config & domain

### `backend/app/main.py`

| | |
|--|--|
| **Why** | FastAPI app factory — entry for `uvicorn app.main:app`. |
| **Called by** | Uvicorn, Docker `api` service, `tests/conftest.py` (TestClient). |
| **Calls** | `configure_logging()`, `get_settings()`, `register_exception_handlers()`, `api_router`. |
| **Request flow** | All HTTP hits `app` → middleware → `/v1/*` routes. |
| **DB flow** | Indirect via route dependencies `get_db()`. |
| **Agent flow** | None (agents run in worker). |
| **Interview** | Where would you add OpenTelemetry? (middleware or lifespan hook here.) |

### `backend/app/config/settings.py`

| | |
|--|--|
| **Why** | Typed configuration from environment (DB URL, JWT secret, Redis, stub mode). |
| **Called by** | Almost every layer via `get_settings()`. |
| **Calls** | `pydantic-settings` only. |
| **Interview** | Why `@lru_cache` on `get_settings()`? (Single instance; avoid re-parsing env per request.) |

### `backend/app/config/logging.py`

| | |
|--|--|
| **Why** | Structured JSON logs for production observability. |
| **Called by** | `main.py`, `worker/main.py`, `execution_engine.py`. |
| **Calls** | `structlog`. |

### `backend/app/domain/enums.py`

| | |
|--|--|
| **Why** | Single source of truth for statuses: `RunStatus`, `AgentType`, `UserRole`, etc. |
| **Called by** | ORM models, repositories, services, agents, API responses. |
| **Calls** | Nothing. |
| **DB flow** | Maps to PostgreSQL ENUM types (see migration). |
| **Agent flow** | `PHASE1_AGENT_SEQUENCE` defines pipeline order. |
| **Interview** | Why StrEnum instead of plain strings? (Type safety + autocomplete; fewer typos.) |

### `backend/app/domain/entities.py`

| | |
|--|--|
| **Why** | Plain dataclasses for domain concepts (optional in Phase 1; repos return ORM models today). |
| **Called by** | Future refactors; documentation of shape. |
| **Calls** | `domain/enums.py`. |
| **Interview** | Difference between domain entity and ORM model? (Entity = business; ORM = persistence detail.) |

---

## 7. Backend — application (use cases)

Application services orchestrate rules. They use **repositories** and raise **application exceptions** (not HTTP exceptions).

### `backend/app/application/exceptions.py`

| | |
|--|--|
| **Why** | `NotFoundError`, `ForbiddenError`, etc. — mapped to HTTP in `api/errors.py`. |
| **Called by** | All `*Service` classes. |
| **Called by (upstream)** | `api/errors.py` exception handlers. |
| **Interview** | Why not raise `HTTPException` in services? (Keeps use cases reusable from worker/CLI.) |

### `backend/app/application/auth/service.py` — **AuthService**

| | |
|--|--|
| **Why** | Register, login, refresh, logout, profile. |
| **Called by** | `api/v1/auth.py`. |
| **Calls** | `UserRepository`, `WorkspaceRepository`, `RefreshTokenRepository`, `hash_password`, `create_access_token`, `AuditRepository`. |
| **Request flow** | `POST /auth/register` → creates user + default workspace + tokens. |
| **DB flow** | `users`, `workspaces`, `workspace_members`, `refresh_tokens`, `audit_events`. |
| **Agent flow** | None. |
| **Interview** | Explain refresh token rotation. (Old token revoked; new token same family; reuse detection can revoke family.) |

### `backend/app/application/workspaces/service.py` — **WorkspaceService**

| | |
|--|--|
| **Why** | List/create/get workspaces; enforce membership. |
| **Called by** | `api/v1/workspaces.py`. |
| **Calls** | `WorkspaceRepository`, `AuditRepository`. |
| **DB flow** | `workspaces`, `workspace_members`. |
| **Interview** | What is the tenant boundary? (`workspace_id` on all projects.) |

### `backend/app/application/projects/service.py` — **ProjectService**

| | |
|--|--|
| **Why** | CRUD for product ideas under a workspace. |
| **Called by** | `api/v1/projects.py`. |
| **Calls** | `ProjectRepository`, `WorkspaceRepository.user_has_access()`. |
| **Request flow** | `POST /workspaces/{id}/projects` with `product_idea` (min 20 chars). |
| **DB flow** | `projects` table. |
| **Agent flow** | `product_idea` + `title` later feed `AgentContext`. |
| **Interview** | How do you prevent cross-tenant data leaks? (Check workspace membership on every project access.) |

### `backend/app/application/runs/service.py` — **RunService**

| | |
|--|--|
| **Why** | Start/list/get/cancel runs; enqueue worker jobs; optional SSE-related publish. |
| **Called by** | `api/v1/runs.py`. |
| **Calls** | `RunRepository`, `JobRepository`, `RunEventPublisher`, project/workspace repos. |
| **Request flow** | `POST /projects/{id}/runs` → 202; run + `run_jobs` row in **one commit**. Also `cancel_run`, `retry_run`. |
| **DB flow** | `consultation_runs`, seeds `agent_executions`. |
| **Agent flow** | Does not run agents — only queues work. |
| **Interview** | Why 202 Accepted instead of 200? (Run is async; client polls or uses SSE.) |

---

## 8. Backend — infrastructure

### `backend/app/infrastructure/persistence/database.py`

| | |
|--|--|
| **Why** | SQLAlchemy engine + `SessionLocal` + `get_db()` generator for FastAPI. |
| **Called by** | `api/deps.py`, `worker/main.py`, tests. |
| **Calls** | `get_settings().database_url`. |
| **DB flow** | Opens/closes session per request or per job. |
| **Interview** | What happens if you forget `db.close()` in the worker? (Connection pool exhaustion.) |

### `backend/app/infrastructure/persistence/models.py`

| | |
|--|--|
| **Why** | ORM tables: `UserModel`, `WorkspaceModel`, `ProjectModel`, `ConsultationRunModel`, `AgentExecutionModel`, `AgentArtifactModel`, `RefreshTokenModel`, `AuditEventModel`. |
| **Called by** | Repositories, Alembic `env.py` (`target_metadata`). |
| **Calls** | `domain/enums` for column types. |
| **DB flow** | This file **is** the schema definition. |
| **Interview** | Why JSONB on `output_payload`? (Flexible agent output before strict UI; queryable in Postgres.) |

### `backend/app/infrastructure/persistence/repositories.py`

| | |
|--|--|
| **Why** | All SQL queries in one place per aggregate. |
| **Called by** | Application services, `ConsultationExecutionEngine`. |
| **Calls** | SQLAlchemy `Session`, `models.py`. |
| **DB flow** | Every INSERT/UPDATE/SELECT for app features. |
| **Key methods** | `RunRepository.create_run()` + `_seed_executions()`, `RunRepository.update_status()`. |
| **Interview** | Repository vs active record pattern? (We hide SQL from services; ORM models stay infrastructure.) |

### `backend/app/infrastructure/security/password.py`

| | |
|--|--|
| **Why** | bcrypt hash/verify — passwords never stored plain text. |
| **Called by** | `AuthService`. |
| **Interview** | Why bcrypt over SHA256? (Designed for passwords; slow = harder to brute force.) |

### `backend/app/infrastructure/security/jwt.py`

| | |
|--|--|
| **Why** | Create/decode access JWTs (15 min). |
| **Called by** | `AuthService`, `api/deps.get_current_user_id()`. |
| **Interview** | Access vs refresh token? (Access = short JWT for API; refresh = opaque DB-stored token for renewal.) |

### `backend/app/infrastructure/redis/client.py`

| | |
|--|--|
| **Why** | Shared Redis connection from `REDIS_URL`. |
| **Called by** | `queue.py`, `events.py`. |

### `backend/app/infrastructure/jobs/job_repository.py` — **JobRepository**

| | |
|--|--|
| **Why** | Durable PostgreSQL queue: claim, complete, fail, DLQ, visibility reclaim, retry reset. |
| **Called by** | `RunService`, `worker/main.py`, failure recovery tests. |
| **Interview** | At-least-once delivery — why idempotent artifact upsert? (Reclaimed jobs may re-run nodes.) |

### `backend/app/infrastructure/redis/queue.py` — **RunJobQueue** (deprecated)

| | |
|--|--|
| **Why** | Phase 1 Redis list — **not used** after Phase 1.5. Kept for reference only. |

### `backend/app/infrastructure/redis/events.py` — **RunEventPublisher**

| | |
|--|--|
| **Why** | Persist event to `run_events`, then pub/sub for live SSE. |
| **Called by** | `RunService`, `ConsultationExecutionEngine`. |
| **Called by (upstream)** | `api/v1/runs.py` `stream_run` replays DB then subscribes. |
| **Interview** | How does SSE work without WebSockets? (HTTP long-lived response; server pushes `event: ...` lines.) |

---

## 9. Backend — API (HTTP)

### `backend/app/api/deps.py`

| | |
|--|--|
| **Why** | `get_current_user_id()` — validates Bearer JWT on protected routes. |
| **Called by** | All routes except auth register/login/refresh. |
| **Calls** | `decode_access_token()`, `UserRepository`. |
| **Request flow** | Runs before route handler when `Depends(get_current_user_id)` is used. |

### `backend/app/api/errors.py`

| | |
|--|--|
| **Why** | Maps `NotFoundError` → 404, `ForbiddenError` → 403, etc. |
| **Called by** | `main.py` at startup. |

### `backend/app/api/schemas/*.py`

| | |
|--|--|
| **Why** | Pydantic request/response bodies for OpenAPI. |
| **Called by** | Matching `api/v1/*.py` routes. |
| **Calls** | Nothing below application layer. |
| **Interview** | DTO vs domain entity? (Schemas = wire format; may differ from DB columns.) |

### `backend/app/api/v1/router.py`

| | |
|--|--|
| **Why** | Combines auth, workspaces, projects, runs routers. |
| **Called by** | `main.py` with prefix `/v1`. |

### `backend/app/api/v1/auth.py`

| | |
|--|--|
| **Why** | HTTP surface for authentication. |
| **Calls** | `AuthService`. |
| **Request flow** | `/auth/register`, `/login`, `/refresh`, `/logout`, `/me`. |

### `backend/app/api/v1/workspaces.py`

| | |
|--|--|
| **Why** | HTTP for workspace list/create/get. |
| **Calls** | `WorkspaceService`. |

### `backend/app/api/v1/projects.py`

| | |
|--|--|
| **Why** | HTTP for projects under `/workspaces/{id}/projects` and `/projects/{id}`. |
| **Calls** | `ProjectService`. |

### `backend/app/api/v1/runs.py`

| | |
|--|--|
| **Why** | Start/list/get/cancel runs + **SSE** `GET /runs/{id}/stream`. |
| **Calls** | `RunService`; Redis pubsub for stream endpoint. |
| **Request flow** | Client opens SSE after `POST .../runs`; receives `agent_started`, `agent_completed`, `run_completed`. |
| **Agent flow** | Observer only — does not execute agents. |
| **Interview** | Who publishes SSE events? (Worker/engine via Redis; API forwards to browser.) |

---

## 10. Backend — agents & worker

### `backend/app/agents/interfaces/base_agent.py`

| | |
|--|--|
| **Why** | Contract: every agent implements `execute(context) -> AgentResult`. |
| **Called by** | Stub agents; future LLM agents. |
| **Calls** | Pydantic `output_schema.validate`. |
| **Agent flow** | Extension point for Phase 2 — swap stub for LLM without changing graph. |
| **Interview** | Strategy pattern? (Yes — interchangeable executors behind same interface.) |

### `backend/app/agents/schemas/*.py`

| | |
|--|--|
| **Why** | Structured output: `BusinessAnalystOutput`, `SystemArchitectOutput`, `CTOReviewOutput`. |
| **Called by** | Stub agents, future LLM structured output parsing. |
| **Interview** | Why validate LLM output with Pydantic? (Prevent broken JSON breaking DB/UI; CTO can compare fields.) |

### `backend/app/agents/state/consultation_state.py`

| | |
|--|--|
| **Why** | LangGraph `TypedDict` state passed node to node. |
| **Called by** | `phase1_graph.py`, `execution_engine.py`. |
| **Agent flow** | Holds `ba_output`, `architect_output`, `cto_output`, `errors`. |

### `backend/app/agents/implementations/stub_agents.py`

| | |
|--|--|
| **Why** | Phase 1 fake agents — realistic schema, `[STUB]` content, no API cost. |
| **Called by** | `execution_engine` via `get_stub_agent()`. |
| **Calls** | Schema classes; returns `AgentResult` + artifact dicts. |
| **Agent flow** | This **is** the agent logic until Phase 2. |
| **Interview** | How do you test without OpenAI? (`AGENT_EXECUTION_MODE=stub` — ADR-0009.) |

### `backend/app/agents/graph/phase1_graph.py`

| | |
|--|--|
| **Why** | Defines nodes and edges: ingest → BA → architect → CTO → finalize. |
| **Called by** | `ConsultationExecutionEngine._build_handlers()`. |
| **Calls** | LangGraph `StateGraph`, `END`. |
| **Interview** | LangGraph vs plain Python chain? (Checkpointing, branching, parallel phases in Phase 2.) |

### `backend/app/agents/engine/execution_engine.py` — **ConsultationExecutionEngine**

| | |
|--|--|
| **Why** | **Core orchestrator** — runs graph, updates DB, publishes Redis events. |
| **Called by** | `worker/main.py` `process_job()`. |
| **Calls** | `RunRepository`, `ProjectRepository`, `build_phase1_graph()`, stub agents, `RunEventPublisher`. |
| **DB flow** | Full run lifecycle on `consultation_runs`, `agent_executions`, `agent_artifacts`. |
| **Agent flow** | See [§3.4](#34-agent-flow--inside-execution-engine). |
| **Interview** | Where would you add retry per failed node? (In `_run_agent_node` before marking failed; or LangGraph conditional edge.) |

### `backend/app/worker/main.py`

| | |
|--|--|
| **Why** | Infinite loop: dequeue → `ConsultationExecutionEngine.execute(run_id)`. |
| **Called by** | Docker `worker` service; `python -m app.worker.main`. |
| **Calls** | `JobRepository.claim_next()`, `ConsultationExecutionEngine`. |
| **Interview** | Worker crash? Job stays `processing` until visibility timeout → reclaimed; LangGraph resumes from checkpoint; user can `POST /runs/{id}/retry`. |

---

## 11. Database & migrations

### `backend/alembic.ini` + `backend/alembic/env.py`

| | |
|--|--|
| **Why** | Alembic reads `DATABASE_URL` and `Base.metadata` to run migrations. |
| **Called by** | `alembic upgrade head`, `Makefile migrate`. |
| **Calls** | `app.infrastructure.persistence.models.Base`. |

### `backend/alembic/versions/001_initial_schema.py` + `002_phase15_hardening.py`

| | |
|--|--|
| **Why** | Phase 1 tables; Phase 1.5 adds `run_jobs`, `run_events`, `llm_usage`, `cancel_requested_at`. |
| **DB flow** | Source of truth for production schema history. |
| **Interview** | Alembic vs `create_all()`? (Production must use migrations; tests use `create_all` on SQLite.) |

**ER summary for juniors:**

```
users ──< workspace_members >── workspaces ──< projects ──< consultation_runs ──< agent_executions ──< agent_artifacts
users ──< refresh_tokens
```

---

## 12. Frontend

### `frontend/src/lib/api-client.ts`

| | |
|--|--|
| **Why** | All `fetch` calls to `/v1` with Bearer token. |
| **Called by** | Login, register, dashboard pages. |
| **Request flow** | Browser → `NEXT_PUBLIC_API_URL` → FastAPI. |

### `frontend/src/lib/auth.ts`

| | |
|--|--|
| **Why** | Stores `access_token`, `refresh_token`, `workspace_id` in `localStorage`. |
| **Called by** | Auth pages, dashboard. |
| **Interview** | Security note for juniors: localStorage is OK for Phase 1 dev; production often prefers httpOnly cookies.

### `frontend/src/app/register/page.tsx` & `login/page.tsx`

| | |
|--|--|
| **Why** | Auth UI. |
| **Calls** | `api.register()` / `api.login()`, `saveSession()`, redirect `/dashboard`. |

### `frontend/src/app/dashboard/page.tsx`

| | |
|--|--|
| **Why** | List/create projects; button to start consultation. |
| **Calls** | `api.createProject()`, `api.startRun()`, `api.getRun()`. |
| **Request flow** | `startRun` redirects to `/runs/[id]` for fetch-based SSE + usage card. |
| **Agent flow** | User triggers worker indirectly — no agent code in frontend. |

### `frontend/src/components/ui/*`

| | |
|--|--|
| **Why** | shadcn-style Button, Input, Card — consistent UI. |
| **Called by** | Pages. |

### `frontend/package.json`, `next.config.ts`, `tailwind.config.ts`

| | |
|--|--|
| **Why** | Tooling for Next.js 15 + Tailwind build. |
| **Called by** | `npm run dev` / Docker `web` build. |

---

## 13. Tests

| File | Why | What it proves |
|------|-----|----------------|
| `tests/conftest.py` | SQLite in-memory DB + TestClient + Redis mocks | API tests without Docker |
| `tests/test_auth.py` | Register/login/me | Auth pipeline works |
| `tests/test_projects.py` | Create/get project | Tenancy + CRUD |
| `tests/test_agents.py` | Stub output validates against Pydantic | Agent contracts stable |
| `tests/test_execution_engine.py` | Full graph in-process | 3 agents complete, DB rows updated |
| `tests/test_failure_recovery.py` | Jobs, reclaim, cancel, retry, usage | Phase 1.5 regression suite |

**Run:** `cd backend && pytest tests -v`

**Interview:** Why mock Redis in API tests? (CI has no Redis; queue side effects are not what auth tests verify.)

---

## 14. Documentation & ADRs

| Doc | Purpose |
|-----|---------|
| `docs/ARCHITECTURE.md` | System diagram, schema, API list, phases |
| `docs/API.md` | Endpoint cheat sheet |
| `docs/adr/*.md` | **Why** we chose monorepo, worker split, stub agents, etc. |

When you change architecture, add or update an ADR — not only code.

---

## 15. Junior maintenance playbook

### Local setup (daily)

```bash
cp .env.example .env
docker compose up -d postgres redis
cd backend && pip install -e ".[dev]" && alembic upgrade head
# Terminal 1
uvicorn app.main:app --reload --port 8000
# Terminal 2
python -m app.worker.main
# Terminal 3
cd frontend && npm install && npm run dev
```

### "Run stuck in `running`"

1. Is the **worker** process running?
2. Check `run_jobs`: status `processing` with expired `visibility_timeout_at` → will be reclaimed.
3. Check `consultation_runs.status`, `cancel_requested_at`, and `agent_executions`.
4. For failed runs: `POST /v1/runs/{id}/retry`.
5. Read worker logs for exceptions.

### Add a new field to project

1. `models.py` → column  
2. New Alembic revision → `alembic revision --autogenerate -m "..."`  
3. `ProjectService._to_dict()` + `api/schemas/project.py`  
4. Frontend form + `api-client.ts`  
5. Test in `test_projects.py`

### Sprint 3 — Discovery LLM agents (default graph)

1. Set `GRAPH_VERSION=v2-phase2-discovery` (default in settings) for **Planner → BA → Architect** only.  
2. Set `AGENT_EXECUTION_MODE=llm`. Without API keys, `StubLLMClient` returns schema-valid JSON via stub agents.  
3. Prompts load from `prompt_templates/` via `PromptLoader` + `PromptRenderer`; `LLMAgent` validates Pydantic output and builds artifacts via `artifacts/builders.py`.  
4. Full 8-agent pipeline: `GRAPH_VERSION=v2-phase2-full`.  
5. Evaluation: [AGENT_EVALUATION_FRAMEWORK.md](./AGENT_EVALUATION_FRAMEWORK.md), demo ideas: [DEMO_SCENARIOS.md](./DEMO_SCENARIOS.md).  
6. Tests: `pytest tests/test_discovery_pipeline.py` (optional live: `pytest -m llm` with `GOOGLE_API_KEY`).

### Sprint 3.6 — OpenAI validation gate

```bash
set OPENAI_API_KEY=sk-...
set DEFAULT_LLM_PROVIDER=openai
set OPENAI_MODEL=gpt-5-mini
set AGENT_EXECUTION_MODE=llm
python scripts/run_openai_validation_gate.py
```

Reports: [OPENAI_VALIDATION_REPORT.md](./OPENAI_VALIDATION_REPORT.md), [OPENAI_COST_ANALYSIS.md](./OPENAI_COST_ANALYSIS.md), [OPENAI_PROMPT_REVIEW.md](./OPENAI_PROMPT_REVIEW.md).

### Do NOT

- Put SQL in `api/v1/*.py`  
- Import FastAPI in `application/`  
- Call OpenAI from route handlers  
- Skip workspace access checks on new endpoints  

---

## 16. Glossary

| Term | Meaning |
|------|---------|
| **Workspace** | Tenant — team/org boundary |
| **Project** | One product idea |
| **Consultation run** | One execution of the agent pipeline for a project |
| **Agent execution** | One agent's row for a run (BA, architect, CTO) |
| **Artifact** | Deliverable document (BRD, architecture doc, etc.) |
| **Stub agent** | Placeholder agent with fake but schema-valid output |
| **Use case** | Class in `application/` — one business workflow |

---

## Quick reference — who calls whom

```
Browser
  → frontend (api-client)
    → api/v1/*.py
      → application/*Service
        → infrastructure/repositories
          → models.py → PostgreSQL

Browser → POST /runs → RunService → PostgreSQL run_jobs (atomic)
Worker → JobRepository.claim_next() → ConsultationExecutionEngine
  → LangGraph (phase1_graph) + checkpointer
    → stub_agents → UsageService (llm_usage rows)
  → repositories → PostgreSQL
  → RunEventPublisher (run_events + Redis) → api/runs stream → Browser fetch SSE
```

---

*Last updated for Phase 2 Sprint 3 (discovery agents). For API details see [API.md](./API.md). For design rationale see [adr/README.md](./adr/README.md).*
