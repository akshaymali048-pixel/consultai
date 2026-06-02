# CONSULTAI — Deployment Guide

Deploy the API, worker, frontend, Postgres, and Redis for staging or production.

## Architecture

| Service | Role | Default port |
|---------|------|----------------|
| `api` | FastAPI HTTP + SSE | 8010 |
| `worker` | Job consumer + LangGraph | — |
| `web` | Next.js UI | 3002 |
| `postgres` | System of record | 5432 |
| `redis` | SSE pub/sub | 6379 |

## Prerequisites

- Docker 24+ (or Python 3.11 + Node 20 for manual deploy)
- OpenAI API key (or `AGENT_EXECUTION_MODE=stub` for demos only)
- Strong `JWT_SECRET_KEY` (32+ random bytes)

## Environment variables

Copy `.env.example` to `backend/.env` and set at minimum:

| Variable | Production notes |
|----------|------------------|
| `ENVIRONMENT` | `production` |
| `JWT_SECRET_KEY` | Required — never use default |
| `DATABASE_URL` | Managed Postgres URL |
| `REDIS_URL` | Managed Redis URL |
| `OPENAI_API_KEY` | Server-side only |
| `AGENT_EXECUTION_MODE` | `llm` |
| `GRAPH_VERSION` | `v2-phase2-discovery` or `v2-phase2-implementation` |
| `CORS_ORIGINS` | JSON array of your UI origins |

Frontend (`frontend/.env.local` or build-time):

```
NEXT_PUBLIC_API_URL=https://api.yourdomain.com/v1
```

## Local development (recommended)

```powershell
# Infra
docker compose up -d postgres redis

# DB
cd backend
alembic upgrade head

# Three terminals
uvicorn app.main:app --reload --host 0.0.0.0 --port 8010
python -m app.worker.main
cd ../frontend && npm run dev -- -p 3002
```

## Docker Compose (development)

```bash
docker compose up --build
```

Build context is the **repository root** so `prompt_templates/` and `pip install -e ".[llm]"` are included in API/worker images.

> Default compose uses `--reload` and volume mounts — **not for production**.

## Docker Compose (production overlay)

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

Set in `.env` before starting:

- `ENVIRONMENT=production`
- `JWT_SECRET_KEY` — 32+ random characters (not the template default)
- `AGENT_EXECUTION_MODE=llm` and provider API keys
- `NEXT_PUBLIC_API_URL` — public API URL used at frontend **build** time
- `CORS_ORIGINS` — JSON array of your UI origin(s)

Probes:

| Endpoint | Use |
|----------|-----|
| `GET /health` | Liveness |
| `GET /health/ready` | Readiness (Postgres + Redis); returns 503 if degraded |

OpenAPI (`/docs`) is disabled automatically when `ENVIRONMENT=production`.

## Production checklist

1. Run migrations before traffic: `alembic upgrade head`
2. Run **one or more** worker replicas (same `DATABASE_URL`, unique `WORKER_ID` per process)
3. Do **not** expose Postgres/Redis publicly
4. Set `CORS_ORIGINS` to your real UI domain
5. API/worker images include LLM extras and `prompt_templates/` (see `backend/Dockerfile`)
6. Use HTTPS termination (nginx, ALB, or Cloudflare)
7. Point load balancer readiness checks at `/health/ready`

## Graph versions

| `GRAPH_VERSION` | Agents |
|-----------------|--------|
| `v2-phase2-discovery` | Planner → BA → Architect |
| `v2-phase2-implementation` | Discovery + BE/FE/QA (parallel) → PM → CTO |
| `v2-phase2-full` | Full 8-agent graph with parallel specialists |

## Health checks

- **Liveness:** `GET /health` → `{"status":"ok"}`
- **Readiness:** verify Postgres + Redis connectivity before routing traffic (add `/health/ready` in a future release)

## Scaling workers

```bash
WORKER_ID=worker-a python -m app.worker.main
WORKER_ID=worker-b python -m app.worker.main
```

Jobs use `FOR UPDATE SKIP LOCKED` — multiple workers are safe.

## Related docs

- [RUNBOOK.md](RUNBOOK.md) — incidents and recovery
- [DEVELOPER_GUIDE.md](DEVELOPER_GUIDE.md) — local setup detail
- [API.md](API.md) — REST contract
