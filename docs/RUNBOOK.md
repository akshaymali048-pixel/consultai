# CONSULTAI — Operations Runbook

Quick responses for common production and local issues.

## Health checks

| Endpoint | Meaning |
|----------|---------|
| `GET /health` | Process is up (liveness) |
| `GET /health/ready` | Postgres + Redis reachable (readiness); HTTP 503 if degraded |

Use `/health/ready` for load balancer and Kubernetes readiness probes.

## Run stuck in `queued` or `running`

**Symptoms:** UI shows running forever; no new events; zero tokens.

**Checks:**

1. Is the worker running? `python -m app.worker.main` from `backend/`
2. Is Postgres reachable? `DATABASE_URL` in `backend/.env`
3. Is Redis reachable? Required for live SSE (replay still works from DB)

**Fix stale locks** (job `processing` after worker crash):

The worker automatically calls `release_expired_locks()` when `JOB_VISIBILITY_TIMEOUT_SECONDS` elapses (default 600s). To recover immediately, restart the worker after the timeout or reset the job in SQL (advanced).

## Duplicate workers

**Symptoms:** Intermittent failures, duplicate processing.

**Fix:** Stop all `app.worker.main` processes; keep **one** worker (or multiple with unique `WORKER_ID` values intentionally).

```powershell
Get-CimInstance Win32_Process -Filter "name = 'python.exe'" |
  Where-Object { $_.CommandLine -like '*app.worker.main*' }
```

## LLM errors (400 temperature, etc.)

**Symptoms:** Run `failed`; planner/BA/architect errors in `error_summary`.

- `gpt-5-*` models do not accept custom `temperature` — ensure latest `openai_adapter.py` is deployed
- Restart worker after backend code changes (worker does not auto-reload)

**UI:** Use **Retry run** on the run detail page.

## Stub artifacts (`[STUB]` text, 0 tokens)

**Cause:** `AGENT_EXECUTION_MODE=stub` or missing `OPENAI_API_KEY`.

**Fix:** Set `AGENT_EXECUTION_MODE=llm` and valid `OPENAI_API_KEY` in `backend/.env`; restart worker.

## Frontend cannot reach API

**Symptoms:** `Failed to fetch`, `ERR_CONNECTION_REFUSED`.

1. API running on port in `NEXT_PUBLIC_API_URL` (often `8010` locally)
2. `CORS_ORIGINS` includes UI origin (e.g. `http://localhost:3002`)
3. `frontend/.env.local` matches API port

## Port 3002 already in use

```powershell
netstat -ano | findstr ":3002"
Stop-Process -Id <PID> -Force
cd frontend && npm run dev -- -p 3002
```

## Cannot start second consultation (409)

Only one active run per project. Open the existing run from **Run history** on the dashboard or use **Cancel run**.

## Database migrations

```bash
cd backend
alembic upgrade head
```

After pulling schema changes, always migrate before starting API/worker.

## Validation gates (quality)

```bash
cd backend
python scripts/run_openai_validation_gate.py
python scripts/run_implementation_validation_gate.py
```

Requires `OPENAI_API_KEY` and `AGENT_EXECUTION_MODE=llm`.

## Logs

- API/worker: JSON structlog to stdout
- Look for `job_claimed`, `run_execution_failed`, `llm_client_fallback_stub`

## Escalation data to collect

- `run_id` (UUID)
- `consultation_runs.status` and `error_summary`
- Worker log lines around `job_claimed`
- `llm_usage` rows for the run (`provider`, `total_tokens`)
