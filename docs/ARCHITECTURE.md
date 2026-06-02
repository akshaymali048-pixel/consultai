# CONSULTAI — Production Architecture

**Version:** 1.2  
**Status:** Phase 1 + 1.5 implemented · **Phase 2 designed (not coded)**  
**Scope:** Phase 1–3 roadmap + production hardening + multi-agent consulting  
**Phase 1.5 design:** [PHASE1_5_DESIGN.md](./PHASE1_5_DESIGN.md)  
**Phase 2 design:** [PHASE2_DESIGN.md](./PHASE2_DESIGN.md)

---

## 1. Executive Summary

CONSULTAI is a multi-tenant SaaS platform that orchestrates specialized AI consulting agents via **LangGraph**, persists structured deliverables in **PostgreSQL**, streams progress to clients over **SSE**, and scales horizontally behind **Docker Compose** (dev/staging) and **Kubernetes** (production).

Design principles:

| Principle | Application |
|-----------|-------------|
| Clean architecture | Domain → Application → Infrastructure layers; agents are application services |
| Multi-tenancy | Workspace-scoped data; row-level security via `workspace_id` |
| Idempotent orchestration | Agent runs are versioned, retryable, checkpointed in LangGraph |
| Event-driven UX | SSE for streaming; webhooks optional in Phase 3 |
| Fail-safe AI | Timeouts, retries, partial failure recovery, human-readable error surfaces |

---

## 2. High-Level Architecture

```mermaid
flowchart TB
    subgraph clients [Clients]
        Web[Next.js Web App]
    end

    subgraph edge [Edge Layer]
        CDN[CDN / Static Assets]
        GW[API Gateway / Reverse Proxy]
    end

    subgraph app [Application Tier]
        API[FastAPI API Service]
        Worker[Agent Worker Service]
    end

    subgraph data [Data Tier]
        PG[(PostgreSQL)]
        Redis[(Redis)]
        Chroma[(ChromaDB)]
    end

    subgraph external [External]
        LLM[LLM Providers OpenAI / Anthropic]
    end

    Web --> CDN
    Web --> GW
    GW --> API
    API --> PG
    API --> Redis
    API --> Worker
    Worker --> PG
    Worker --> Redis
    Worker --> Chroma
    Worker --> LLM
    API --> Chroma
```

### 2.1 Service Boundaries

| Service | Responsibility | Scaling |
|---------|----------------|---------|
| **web** | Next.js 15 App Router, SSR/CSR, auth UI, project dashboard, SSE consumer | Horizontal (stateless) |
| **api** | REST + SSE, JWT auth, CRUD, orchestration triggers, export jobs | Horizontal |
| **worker** | LangGraph execution, LLM calls, document generation, retries | Horizontal (queue-backed) |
| **postgres** | System of record | Vertical + read replicas (prod) |
| **redis** | SSE pub/sub, cancel signals (Phase 1.5); ~~job queue~~ moved to PG | Cluster (prod) |
| **chromadb** | Embeddings for idea similarity, RAG over past projects (Phase 3+) | Dedicated instance |

### 2.2 Request Flow — Project Consultation Run

```mermaid
sequenceDiagram
    participant U as User
    participant W as Next.js
    participant A as FastAPI
    participant R as Redis
    participant K as Worker
    participant G as LangGraph
    participant DB as PostgreSQL

    U->>W: Submit product idea
    W->>A: POST /projects/{id}/runs
    A->>DB: Create consultation_run (pending)
    A->>R: Enqueue run job
    A-->>W: 202 + run_id
    W->>A: GET /runs/{id}/stream (SSE)
    K->>R: Dequeue job
    K->>G: Execute graph with checkpoints
    loop Each agent node
        G->>DB: Persist agent_output + artifacts
        G->>R: Publish progress event
        R-->>A: Fan-out to SSE subscribers
        A-->>W: agent_started / chunk / completed
    end
    G->>DB: Mark run completed
    A-->>W: run_completed
```

### 2.3 Phase Delivery Map

| Phase | Agents | Capabilities |
|-------|--------|--------------|
| **1** ✅ | BA, Architect, CTO Review | Auth, workspaces, projects, runs, LangGraph stub, Redis list queue |
| **1.5** ✅ | *(hardening only)* | Durable PG jobs, DLQ, cancel, checkpoints, retry, atomic enqueue, SSE+replay, usage tracking |
| **2** ✅ | Planner + BA + Architect + BE + FE + QA + PM + CTO | 8-agent pipeline, parallel specialists block, LLM layer, consultation package API — [PHASE2_DESIGN.md](./PHASE2_DESIGN.md) |
| **3** | — | Exports, analytics, K8s hardening, Chroma RAG |

---

## 2.4 Phase 1.5 Architecture (Proposed)

> **Current code** still matches §2.2 (Redis list queue). §2.4 is the **target** after Phase 1.5 implementation.

### 2.4.1 High-Level (Phase 1.5)

```mermaid
flowchart TB
    subgraph clients [Clients]
        Web[Next.js + EventSource SSE]
    end

    subgraph app [Application Tier]
        API[FastAPI]
        Worker[Worker Pool]
    end

    subgraph data [Data Tier]
        PG[(PostgreSQL)]
        PG --> AppTables[public: runs, jobs, events]
        PG --> LG[langgraph: checkpoints]
        Redis[(Redis Pub/Sub)]
    end

    Web -->|REST| API
    Web -->|SSE| API
    API -->|TX: run + job + events| AppTables
    API -->|publish live| Redis
    API -->|subscribe| Redis
    Worker -->|SKIP LOCKED claim| AppTables
    Worker -->|checkpointer| LG
    Worker -->|publish + persist events| Redis
    Worker -->|persist events| AppTables
```

### 2.4.2 Consultation Run Flow (Phase 1.5)

```mermaid
sequenceDiagram
    participant U as User
    participant W as Next.js
    participant A as FastAPI
    participant PG as PostgreSQL
    participant R as Redis
    participant K as Worker

    U->>W: Start consultation
    W->>A: POST /projects/{id}/runs
    A->>PG: BEGIN → run + executions + run_job
    A->>PG: COMMIT
    A->>R: PUBLISH run_queued (best-effort)
    A-->>W: 202 run_id
    W->>A: GET /runs/{id}/stream
    A->>PG: Replay run_events (Last-Event-ID)
    A->>R: SUBSCRIBE live events

    K->>PG: CLAIM run_job (visibility timeout)
    K->>PG: LangGraph + Postgres checkpointer
    loop Each agent node
        K->>K: Check cancel_requested_at
        K->>PG: execution + artifacts + checkpoint
        K->>PG: INSERT run_events
        K->>R: PUBLISH agent_*
        K->>W: via SSE
    end
    alt success
        K->>PG: run completed, job completed
    else max attempts
        K->>PG: job dead_letter, run failed
    else user cancel
        K->>PG: run cancelled, job completed
    end
```

### 2.4.3 Job State Machine (run_jobs)

```mermaid
stateDiagram-v2
    [*] --> pending: API start_run (same TX as run)
    pending --> processing: worker CLAIM
    processing --> completed: engine success
    processing --> pending: crash / timeout (visibility expired)
    processing --> failed: retryable error (attempts left)
    failed --> pending: retry
    failed --> dead_letter: attempts exhausted
    pending --> cancelled: user cancel before claim
    cancelled --> [*]
    completed --> [*]
    dead_letter --> pending: ops POST /runs/id/retry
    dead_letter --> [*]
```

### 2.4.4 Phase 1.5 Schema Additions

| Table / schema | Purpose |
|----------------|---------|
| `run_jobs` | Durable queue (replaces Redis list) |
| `run_events` | SSE replay + audit |
| `consultation_runs.cancel_requested_at` | Cooperative cancel |
| `langgraph.*` | LangGraph Postgres checkpointer |

See [PHASE1_5_DESIGN.md](./PHASE1_5_DESIGN.md) for column-level detail.

---

## 3. Database Schema

### 3.1 Entity Relationship Overview

```mermaid
erDiagram
    users ||--o{ workspace_members : has
    workspaces ||--o{ workspace_members : contains
    workspaces ||--o{ projects : owns
    projects ||--o{ consultation_runs : has
    consultation_runs ||--o{ agent_executions : contains
    agent_executions ||--o{ agent_artifacts : produces
    users ||--o{ refresh_tokens : has
    projects ||--o{ project_exports : optional

    users {
        uuid id PK
        string email UK
        string password_hash
        string full_name
        timestamptz created_at
    }

    workspaces {
        uuid id PK
        string name
        string slug UK
        uuid owner_id FK
        jsonb settings
    }

    projects {
        uuid id PK
        uuid workspace_id FK
        string title
        text product_idea
        string status
        jsonb metadata
    }

    consultation_runs {
        uuid id PK
        uuid project_id FK
        int version
        string status
        string graph_version
        jsonb config
        timestamptz started_at
        timestamptz completed_at
    }

    agent_executions {
        uuid id PK
        uuid run_id FK
        string agent_type
        int sequence_order
        string status
        jsonb input_context
        jsonb output_payload
        text error_message
        int retry_count
    }

    agent_artifacts {
        uuid id PK
        uuid execution_id FK
        string artifact_type
        string title
        text content_markdown
        jsonb structured_data
        string storage_key
    }
```

### 3.2 Table Definitions (PostgreSQL 16+)

```sql
-- Extensions
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "citext";

-- Enums
CREATE TYPE user_role AS ENUM ('owner', 'admin', 'member', 'viewer');
CREATE TYPE project_status AS ENUM ('draft', 'active', 'archived');
CREATE TYPE run_status AS ENUM (
  'pending', 'queued', 'running', 'paused',
  'completed', 'failed', 'cancelled', 'partial'
);
CREATE TYPE agent_type AS ENUM (
  'business_analyst', 'system_architect', 'backend_lead',
  'frontend_lead', 'qa_lead', 'project_manager', 'cto_review'
);
CREATE TYPE execution_status AS ENUM (
  'pending', 'running', 'completed', 'failed', 'skipped', 'retrying'
);
CREATE TYPE artifact_type AS ENUM (
  'brd', 'user_stories', 'architecture_doc', 'database_schema',
  'service_design', 'api_spec', 'frontend_spec', 'test_strategy',
  'sprint_plan', 'cto_review', 'raw_markdown', 'json_export'
);

-- users
CREATE TABLE users (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email         CITEXT NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  full_name     VARCHAR(255) NOT NULL,
  is_active     BOOLEAN NOT NULL DEFAULT TRUE,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- workspaces (tenant boundary)
CREATE TABLE workspaces (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name       VARCHAR(255) NOT NULL,
  slug       VARCHAR(100) NOT NULL UNIQUE,
  owner_id   UUID NOT NULL REFERENCES users(id),
  settings   JSONB NOT NULL DEFAULT '{}',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE workspace_members (
  id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  user_id      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role         user_role NOT NULL DEFAULT 'member',
  joined_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (workspace_id, user_id)
);

-- projects
CREATE TABLE projects (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  created_by    UUID NOT NULL REFERENCES users(id),
  title         VARCHAR(500) NOT NULL,
  product_idea  TEXT NOT NULL,
  status        project_status NOT NULL DEFAULT 'draft',
  metadata      JSONB NOT NULL DEFAULT '{}',
  created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_projects_workspace ON projects(workspace_id, created_at DESC);

-- consultation runs (versioned executions)
CREATE TABLE consultation_runs (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id     UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  version        INT NOT NULL DEFAULT 1,
  status         run_status NOT NULL DEFAULT 'pending',
  graph_version  VARCHAR(50) NOT NULL DEFAULT 'v1',
  phase          SMALLINT NOT NULL DEFAULT 1,
  config         JSONB NOT NULL DEFAULT '{}',
  error_summary  TEXT,
  started_at     TIMESTAMPTZ,
  completed_at   TIMESTAMPTZ,
  created_by     UUID NOT NULL REFERENCES users(id),
  created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (project_id, version)
);
CREATE INDEX idx_runs_project_status ON consultation_runs(project_id, status);

-- agent executions (one row per agent per run)
CREATE TABLE agent_executions (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id          UUID NOT NULL REFERENCES consultation_runs(id) ON DELETE CASCADE,
  agent_type      agent_type NOT NULL,
  sequence_order  SMALLINT NOT NULL,
  status          execution_status NOT NULL DEFAULT 'pending',
  input_context   JSONB NOT NULL DEFAULT '{}',
  output_payload  JSONB,
  token_usage     JSONB,
  error_message   TEXT,
  retry_count     SMALLINT NOT NULL DEFAULT 0,
  max_retries     SMALLINT NOT NULL DEFAULT 3,
  started_at      TIMESTAMPTZ,
  completed_at    TIMESTAMPTZ,
  langgraph_node  VARCHAR(100),
  checkpoint_id   VARCHAR(255),
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (run_id, agent_type)
);
CREATE INDEX idx_executions_run ON agent_executions(run_id, sequence_order);

-- agent artifacts (documents)
CREATE TABLE agent_artifacts (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  execution_id      UUID NOT NULL REFERENCES agent_executions(id) ON DELETE CASCADE,
  artifact_type     artifact_type NOT NULL,
  title             VARCHAR(500) NOT NULL,
  content_markdown  TEXT,
  structured_data   JSONB,
  storage_key       VARCHAR(500),
  checksum          VARCHAR(64),
  version           INT NOT NULL DEFAULT 1,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_artifacts_execution ON agent_artifacts(execution_id);

-- refresh tokens
CREATE TABLE refresh_tokens (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_hash  VARCHAR(255) NOT NULL UNIQUE,
  family_id   UUID NOT NULL,
  expires_at  TIMESTAMPTZ NOT NULL,
  revoked_at  TIMESTAMPTZ,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  user_agent  VARCHAR(500),
  ip_address  INET
);
CREATE INDEX idx_refresh_tokens_user ON refresh_tokens(user_id) WHERE revoked_at IS NULL;

-- audit log (compliance / debugging)
CREATE TABLE audit_events (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id  UUID REFERENCES workspaces(id),
  actor_id      UUID REFERENCES users(id),
  action        VARCHAR(100) NOT NULL,
  resource_type VARCHAR(50) NOT NULL,
  resource_id   UUID,
  metadata      JSONB NOT NULL DEFAULT '{}',
  created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_audit_workspace_time ON audit_events(workspace_id, created_at DESC);

-- Phase 3: exports
CREATE TABLE project_exports (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id  UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  run_id      UUID NOT NULL REFERENCES consultation_runs(id),
  format      VARCHAR(20) NOT NULL,
  status      VARCHAR(20) NOT NULL DEFAULT 'pending',
  storage_key VARCHAR(500),
  created_by  UUID NOT NULL REFERENCES users(id),
  created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

### 3.3 Indexing & Partitioning Strategy (Scale)

- **Hot path:** `projects(workspace_id)`, `consultation_runs(project_id)`, `agent_executions(run_id)`
- **Future:** Partition `audit_events` by month; archive completed runs > 90 days to cold storage (S3)
- **Full-text:** `tsvector` on `product_idea` and `content_markdown` for search (Phase 3)

---

## 4. API Design

Base URL: `https://api.consultai.io/v1`  
Auth: `Authorization: Bearer <access_token>`  
Errors: RFC 7807 Problem Details

### 4.1 Authentication

| Method | Path | Description |
|--------|------|-------------|
| POST | `/auth/register` | Create user + default workspace |
| POST | `/auth/login` | Access + refresh tokens |
| POST | `/auth/refresh` | Rotate refresh token (family rotation) |
| POST | `/auth/logout` | Revoke refresh token family |
| GET | `/auth/me` | Current user profile |

**Token policy**

- Access JWT: 15 min, HS256 or RS256 (prod: RS256 via secrets manager)
- Refresh: opaque, 7 days, rotation on use, reuse detection revokes family

### 4.2 Workspaces

| Method | Path | Description |
|--------|------|-------------|
| GET | `/workspaces` | List user workspaces |
| POST | `/workspaces` | Create workspace |
| GET | `/workspaces/{id}` | Workspace detail |
| PATCH | `/workspaces/{id}` | Update settings |
| GET | `/workspaces/{id}/members` | List members |
| POST | `/workspaces/{id}/members` | Invite/add member |

### 4.3 Projects

| Method | Path | Description |
|--------|------|-------------|
| GET | `/workspaces/{ws_id}/projects` | Paginated project list |
| POST | `/workspaces/{ws_id}/projects` | Create project with `product_idea` |
| GET | `/projects/{id}` | Project + latest run summary |
| PATCH | `/projects/{id}` | Update title/idea/status |
| DELETE | `/projects/{id}` | Soft-delete (archive) |

### 4.4 Consultation Runs (Core)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/projects/{id}/runs` | Start new consultation run |
| GET | `/projects/{id}/runs` | Run history |
| GET | `/runs/{id}` | Run status + agent summary |
| GET | `/runs/{id}/stream` | **SSE** — live agent events |
| POST | `/runs/{id}/cancel` | Cancel in-flight run |
| POST | `/runs/{id}/retry` | Retry failed agents only |

### 4.5 Agent Outputs

| Method | Path | Description |
|--------|------|-------------|
| GET | `/runs/{id}/executions` | All agent executions |
| GET | `/executions/{id}` | Single execution + artifacts |
| GET | `/artifacts/{id}` | Artifact content (markdown/json) |

### 4.6 Phase 3 — Exports & Analytics

| Method | Path | Description |
|--------|------|-------------|
| POST | `/runs/{id}/export` | Generate PDF/MD/ZIP bundle |
| GET | `/exports/{id}` | Export job status + download URL |
| GET | `/workspaces/{id}/analytics` | Run counts, token usage, agent latency |

### 4.7 SSE Event Contract

```
event: run_started
data: {"run_id":"...","project_id":"..."}

event: agent_started
data: {"agent_type":"business_analyst","execution_id":"..."}

event: agent_chunk
data: {"agent_type":"...","content":"partial markdown..."}

event: agent_completed
data: {"agent_type":"...","execution_id":"...","artifact_ids":[...]}

event: agent_failed
data: {"agent_type":"...","error":"...","retryable":true}

event: run_completed
data: {"run_id":"...","status":"completed"}

event: run_failed
data: {"run_id":"...","error_summary":"..."}
```

### 4.8 Representative Request/Response

**Create project**

```json
POST /v1/workspaces/{ws_id}/projects
{
  "title": "CampusEats AI Delivery",
  "product_idea": "Build an AI-powered food delivery application for college students..."
}
```

**Start run (Phase 1 — subset of agents)**

```json
POST /v1/projects/{id}/runs
{
  "agents": ["business_analyst", "system_architect", "cto_review"],
  "config": {
    "llm_model": "gpt-4o",
    "temperature": 0.2,
    "enable_rag": false
  }
}
```

---

## 5. LangGraph Workflow

### 5.1 Shared State Schema

```python
class ConsultationState(TypedDict):
    run_id: str
    project_id: str
    workspace_id: str
    product_idea: str
    title: str
    # Accumulated outputs keyed by agent
    ba_output: dict | None
    architect_output: dict | None
    backend_output: dict | None
    frontend_output: dict | None
    qa_output: dict | None
    pm_output: dict | None
    cto_output: dict | None
    # Control
    errors: list[dict]
    current_agent: str | None
    phase: int
    messages: Annotated[list, add_messages]
```

### 5.2 Phase 1 Graph

```mermaid
stateDiagram-v2
    [*] --> ingest_idea
    ingest_idea --> business_analyst
    business_analyst --> system_architect
    system_architect --> cto_review
    cto_review --> finalize
    finalize --> [*]

    business_analyst --> retry_ba: on failure
    retry_ba --> business_analyst: retry < max
    retry_ba --> failed: max exceeded
```

### 5.3 Phase 2 Full Graph

```mermaid
flowchart LR
    START --> BA[Business Analyst]
    BA --> ARCH[System Architect]
    ARCH --> BE[Backend Lead]
    ARCH --> FE[Frontend Lead]
    BE --> QA[QA Lead]
    FE --> QA
    QA --> PM[Project Manager]
    PM --> CTO[CTO Review]
    CTO --> END_NODE[Finalize]
```

**Parallelism:** Backend and Frontend run in parallel after Architect (fan-out / fan-in join node).

### 5.4 Node Implementation Pattern

Each agent node:

1. Load execution row → `running`
2. Build prompt from `product_idea` + upstream structured outputs
3. Stream tokens → Redis pub/sub → SSE
4. Validate output against **Pydantic schema** (structured output)
5. Persist `agent_artifacts` + `output_payload`
6. Update checkpoint in LangGraph Postgres checkpointer (or Redis fallback)
7. Mark execution `completed` or schedule retry

### 5.5 Structured Output Schemas (per agent)

| Agent | Primary schema fields |
|-------|-------------------------|
| BA | `brd`, `functional_requirements`, `non_functional_requirements`, `user_stories[]`, `acceptance_criteria[]` |
| Architect | `architecture_overview`, `tech_stack`, `scalability`, `database_schema`, `services[]`, `infrastructure` |
| Backend | `api_spec`, `endpoints[]`, `auth_strategy`, `service_boundaries` |
| Frontend | `user_flows[]`, `screen_hierarchy`, `component_tree`, `state_management` |
| QA | `test_strategy`, `test_cases[]`, `risks[]`, `quality_checklist[]` |
| PM | `sprints[]`, `timeline`, `resource_estimates`, `team_allocation` |
| CTO | `review_summary`, `contradictions[]`, `gaps[]`, `recommendations[]`, `risk_assessment` |

### 5.6 Error Recovery

| Mechanism | Behavior |
|-----------|----------|
| **Per-node retry** | Exponential backoff (1s, 2s, 4s), max 3 |
| **Checkpoint resume** | Resume from last successful node after worker crash |
| **Partial completion** | Run status `partial`; `POST /runs/{id}/retry` re-runs failed nodes only |
| **Circuit breaker** | After N LLM failures/minute, pause queue for workspace |

### 5.7 Checkpointer

- **Dev:** `langgraph.checkpoint.sqlite` or Redis
- **Prod:** `langgraph.checkpoint.postgres` using same PostgreSQL cluster (separate schema `langgraph`)

---

## 6. Folder Structure

```
consultai/
├── docker-compose.yml
├── docker-compose.prod.yml
├── .env.example
├── README.md
├── Makefile
│
├── docs/
│   ├── ARCHITECTURE.md          # This document
│   ├── API.md                   # OpenAPI-derived docs
│   └── DEPLOYMENT.md
│
├── frontend/                    # Next.js 15
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.ts
│   ├── next.config.ts
│   ├── Dockerfile
│   └── src/
│       ├── app/
│       │   ├── (auth)/login, register
│       │   ├── (dashboard)/workspaces, projects, runs
│       │   └── api/             # BFF routes if needed
│       ├── components/
│       │   ├── ui/              # shadcn
│       │   ├── projects/
│       │   ├── agents/
│       │   └── layout/
│       ├── lib/
│       │   ├── api-client.ts
│       │   ├── auth.ts
│       │   └── sse.ts
│       ├── hooks/
│       ├── types/
│       └── middleware.ts        # Auth guard
│
├── backend/
│   ├── pyproject.toml
│   ├── Dockerfile
│   ├── alembic/
│   └── app/
│       ├── main.py
│       ├── config/
│       │   ├── settings.py      # Pydantic Settings
│       │   └── logging.py
│       ├── domain/              # Entities, value objects
│       │   ├── user.py
│       │   ├── project.py
│       │   └── consultation.py
│       ├── application/         # Use cases
│       │   ├── auth/
│       │   ├── projects/
│       │   └── runs/
│       ├── infrastructure/
│       │   ├── persistence/     # SQLAlchemy repos
│       │   ├── redis/
│       │   ├── chroma/
│       │   ├── llm/
│       │   └── queue/
│       ├── api/
│       │   ├── v1/
│       │   │   ├── router.py
│       │   │   ├── auth.py
│       │   │   ├── workspaces.py
│       │   │   ├── projects.py
│       │   │   └── runs.py
│       │   ├── deps.py
│       │   └── middleware.py
│       ├── agents/              # LangGraph + prompts
│       │   ├── graph/
│       │   │   ├── builder.py
│       │   │   ├── phase1.py
│       │   │   └── phase2.py
│       │   ├── nodes/
│       │   ├── schemas/
│       │   ├── prompts/
│       │   └── tools/
│       └── worker/
│           ├── main.py
│           └── consumer.py
│
├── tests/
│   ├── backend/
│   │   ├── unit/
│   │   ├── integration/
│   │   └── e2e/
│   └── frontend/
│
└── infra/
    ├── nginx/
    ├── prometheus/              # Phase 3
    └── k8s/                     # Phase 3
```

---

## 7. Deployment Architecture

### 7.1 Docker Compose (Development / Staging)

```yaml
services:
  postgres:     # 16-alpine, volume, healthcheck
  redis:        # 7-alpine
  chromadb:     # latest
  api:          # FastAPI, hot-reload in dev
  worker:       # Same image, different CMD
  web:          # Next.js standalone build
  nginx:        # TLS termination (staging+)
```

**Networks:** `consultai-internal` (DB, Redis, Chroma, workers), `consultai-edge` (nginx → web, api)

### 7.2 Environment Separation

| Env | Purpose | LLM | DB |
|-----|---------|-----|-----|
| `local` | Developer machines | Mock or real (env flag) | Docker PG |
| `staging` | Pre-prod integration | Real, rate-limited | Managed PG |
| `production` | Customer traffic | Real, budget alerts | HA PG + replicas |

Config via **Pydantic Settings** + `.env` + secrets manager (AWS SM / Vault in prod).

### 7.3 Production (Kubernetes — Phase 3)

```mermaid
flowchart TB
    subgraph k8s [EKS / GKE]
        Ingress[Ingress + cert-manager]
        WebDep[Deployment web x3]
        APIDep[Deployment api x3]
        WorkerDep[Deployment worker x5 HPA]
        subgraph stateful [Managed Services]
            RDS[(RDS PostgreSQL)]
            ElastiCache[(ElastiCache Redis)]
        end
    end
    Ingress --> WebDep
    Ingress --> APIDep
    APIDep --> RDS
    WorkerDep --> RDS
    WorkerDep --> ElastiCache
```

- **HPA:** Worker on queue depth; API on CPU/latency
- **Migrations:** Alembic init container before API rollout
- **Observability:** OpenTelemetry → Grafana Cloud / Datadog

---

## 8. Security Architecture

### 8.1 Authentication & Authorization

| Layer | Control |
|-------|---------|
| Transport | TLS 1.3 everywhere; HSTS |
| AuthN | JWT access + rotating refresh tokens |
| AuthZ | RBAC per workspace (`owner > admin > member > viewer`) |
| Multi-tenancy | Every query filtered by `workspace_id` from JWT claims |
| Passwords | bcrypt cost 12 |
| CSRF | SameSite cookies for refresh; double-submit for forms |

### 8.2 API Security

- Rate limiting: Redis sliding window (100 req/min user, 10 runs/hour/workspace on free tier)
- Input validation: Pydantic v2 strict mode; max `product_idea` 50k chars
- SSE: Short-lived stream tokens bound to `run_id` + user
- CORS: Allowlist per environment
- Security headers: CSP, X-Frame-Options, etc.

### 8.3 Secrets & Data

| Secret | Storage |
|--------|---------|
| JWT signing key | KMS / env (never in repo) |
| LLM API keys | Worker-only env; not exposed to frontend |
| DB credentials | Secrets manager; IAM auth optional |
| PII | Email only Phase 1; encrypt at rest (RDS) |

### 8.4 AI-Specific Security

- Prompt injection mitigation: system prompt isolation, output schema validation, no tool execution without allowlist
- Tenant isolation in Chroma: collection per `workspace_id`
- Audit log for run creation, export, member changes
- SOC2 path: retention policies, deletion on workspace destroy

---

## 9. Scalability Strategy

### 9.1 Horizontal Scaling

| Component | Strategy |
|-----------|----------|
| API | Stateless; scale on p95 latency |
| Worker | Queue consumers; scale on `queue_depth` |
| PostgreSQL | Read replicas for dashboards; connection pooling (PgBouncer) |
| Redis | Cluster mode; separate pub/sub for SSE |
| Chroma | Sharded by workspace; async indexing |

### 9.2 Performance Targets (SLO)

| Metric | Target |
|--------|--------|
| API p95 (non-AI) | < 200ms |
| Run enqueue | < 500ms |
| First SSE event | < 3s after worker pickup |
| Full Phase 1 run | < 8 min (model dependent) |
| Uptime | 99.9% |

### 9.3 Cost Controls

- Token budgets per workspace tier
- Model routing: cheaper model for drafts, premium for final
- Cache LLM responses keyed by `hash(product_idea + agent + graph_version)` in Redis (TTL 24h, opt-in)

### 9.4 Data Growth

- Artifact blobs > 1MB → S3-compatible object store; DB holds pointer
- Run archival job moves old runs to cold storage
- Vector index rebuild async; never block user path

---

## 10. Cross-Cutting Concerns

### 10.1 Logging (Structured)

```json
{
  "timestamp": "ISO8601",
  "level": "INFO",
  "service": "worker",
  "trace_id": "uuid",
  "workspace_id": "uuid",
  "run_id": "uuid",
  "agent_type": "business_analyst",
  "event": "agent_completed",
  "duration_ms": 45000,
  "token_usage": {"input": 1200, "output": 3400}
}
```

### 10.2 Configuration Management

```python
class Settings(BaseSettings):
    environment: Literal["local", "staging", "production"]
    database_url: PostgresDsn
    redis_url: RedisDsn
    chroma_host: str
    jwt_secret: SecretStr
    llm_provider: Literal["openai", "anthropic"]
    llm_api_key: SecretStr
    graph_phase: int = 1
```

### 10.3 Testing Strategy

| Layer | Approach |
|-------|----------|
| Unit | Domain + agent output parsers; pytest |
| Integration | API + DB (Testcontainers PostgreSQL) |
| Agent | Golden-file comparisons on fixture ideas (mocked LLM) |
| E2E | Playwright: register → create project → run → view artifacts |
| Load | k6 on SSE + run enqueue (Phase 3) |

---

## 11. Phase 1 Implementation Checklist (Post-Approval)

Upon approval, implementation delivers:

- [ ] Monorepo scaffold + Docker Compose
- [ ] PostgreSQL migrations (Alembic)
- [ ] FastAPI: auth, workspaces, projects, runs, SSE
- [ ] LangGraph Phase 1 graph (BA → Architect → CTO)
- [ ] Worker + Redis queue
- [ ] Next.js: auth pages, dashboard, project wizard, live run viewer
- [ ] pytest suite + Playwright smoke tests
- [ ] README + API.md + `.env.example`

**Explicitly deferred to Phase 2:** Backend, Frontend, QA, PM agents  
**Explicitly deferred to Phase 3:** Exports, analytics, K8s manifests

---

## 12. Key Architectural Decisions (ADR Summary)

| # | Decision | Rationale | Alternatives rejected |
|---|----------|-----------|----------------------|
| 1 | Separate API + Worker | Long LLM runs must not block HTTP workers | Inline async in API |
| 2 | LangGraph over raw chains | Checkpointing, branching, retries native | Simple LangChain LCEL only |
| 3 | PostgreSQL as SoT | ACID, JSONB for agent payloads, mature ops | MongoDB |
| 4 | SSE over WebSockets | One-way streaming sufficient; simpler infra | WebSockets |
| 5 | Structured Pydantic outputs | Reliable UI rendering + CTO cross-check | Free-form markdown only |
| 6 | Workspace tenancy | B2B SaaS standard | User-only tenancy |
| 7 | Monorepo | Shared types, single Docker Compose, faster iteration | Polyrepo |

---

## 13. Approval Gate

**No application code will be generated until you confirm:**

1. Architecture alignment with product vision  
2. Phase 1 scope (BA + Architect + CTO only)  
3. LLM provider preference (OpenAI / Anthropic / both)  
4. Deployment target for initial dev (Docker Compose local is assumed)

Reply with **"Approved — proceed Phase 1"** (and any adjustments) to begin implementation.
