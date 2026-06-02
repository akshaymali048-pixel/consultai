# Project structure

Monorepo layout for ConsultAI. Only paths marked **deploy** ship to production.

```
consultai/
├── backend/                 # **deploy** — FastAPI API + worker
│   ├── app/
│   │   ├── api/           # HTTP routes, error handlers
│   │   ├── application/   # Use cases (runs, auth, projects)
│   │   ├── agents/        # LangGraph, prompts, artifacts
│   │   ├── config/        # Settings, logging
│   │   ├── domain/        # Enums, shared types
│   │   ├── infrastructure/# DB, Redis, LLM, jobs
│   │   └── worker/        # Background job consumer
│   ├── alembic/           # Database migrations
│   ├── scripts/           # Dev/ops utilities (not in runtime image logic)
│   ├── tests/
│   └── Dockerfile         # Build context = repository root
├── frontend/              # **deploy** — Next.js 15 App Router
├── prompt_templates/      # **deploy** — Versioned agent prompts (mounted in image)
├── docs/                  # Architecture, deployment, showcase
├── .github/workflows/     # CI (pytest + frontend build)
├── docker-compose.yml     # Local dev stack
├── docker-compose.prod.yml# Production overlay (no reload, readiness probes)
└── .env.example           # Environment template
```

## Not part of the production deploy

| Path | Notes |
|------|--------|
| `self-evaluating-rag/` | Separate RAG experiment; excluded from Docker build |
| `agent-tools/`, `mcps/`, `terminals/` | IDE/session artifacts — gitignored |
| `.venv/`, `node_modules/`, `.next/` | Local build outputs — gitignored |

## Runtime processes

1. **API** — `uvicorn app.main:app` (port 8000 in Docker, 8010 common locally)
2. **Worker** — `python -m app.worker.main` (required for runs; one or more replicas)
3. **Web** — Next.js standalone (`frontend/Dockerfile`)

Health endpoints: `GET /health` (liveness), `GET /health/ready` (Postgres + Redis).
