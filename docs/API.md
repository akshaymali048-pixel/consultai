# CONSULTAI API v1

Base URL: `http://localhost:8000/v1`  
Auth: `Authorization: Bearer <access_token>`

Interactive docs: `GET /docs`

## Authentication

| Method | Path | Description |
|--------|------|-------------|
| POST | `/auth/register` | Register user + default workspace |
| POST | `/auth/login` | Access + refresh tokens |
| POST | `/auth/refresh` | Rotate refresh token |
| POST | `/auth/logout` | Revoke refresh family |
| GET | `/auth/me` | Current user + workspaces |

## Workspaces

| Method | Path | Description |
|--------|------|-------------|
| GET | `/workspaces` | List workspaces |
| POST | `/workspaces` | Create workspace |
| GET | `/workspaces/{id}` | Workspace detail |

## Projects

| Method | Path | Description |
|--------|------|-------------|
| GET | `/workspaces/{ws_id}/projects` | List projects |
| POST | `/workspaces/{ws_id}/projects` | Create project |
| GET | `/projects/{id}` | Get project |
| PATCH | `/projects/{id}` | Update project |

## Consultation runs

| Method | Path | Description |
|--------|------|-------------|
| POST | `/projects/{id}/runs` | Start run (202) — atomically creates `run_jobs` row |
| GET | `/projects/{id}/runs` | Run history |
| GET | `/runs/{id}` | Run + executions |
| POST | `/runs/{id}/cancel` | Cancel run (sets `cancel_requested_at`) |
| POST | `/runs/{id}/retry` | Retry failed/partial/cancelled run (requeues job) |
| GET | `/runs/{id}/stream` | SSE progress (async; supports replay) |

### SSE (`GET /runs/{id}/stream`)

- **Content-Type:** `text/event-stream`
- **Auth:** `Authorization: Bearer <token>` (use `fetch` + `ReadableStream`; native `EventSource` cannot send headers)
- **Replay:** Optional header `Last-Event-ID: <run_events.id>` — server replays persisted events from `run_events`, then live Redis pub/sub
- **Persistence:** Events written to `run_events` before Redis publish (durable replay)

### SSE event types

- `connected`, `run_started`, `run_queued`, `run_queued` (retry)
- `agent_started`, `agent_completed`, `agent_failed`, `agent_chunk`
- `run_completed`, `run_failed`, `run_cancelled`

## LLM usage & cost (Phase 1.5)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/runs/{id}/usage` | Per-run token/cost breakdown by agent |
| GET | `/workspaces/{id}/usage` | Workspace aggregate (`?from=&to=` optional) |
| GET | `/workspaces/{id}/usage/daily` | Daily rollup (`?days=30`, max 365) |

Response fields (run usage): `total_tokens`, `estimated_cost_usd`, `agents[]` with `agent_name`, `model_name`, `prompt_tokens`, `completion_tokens`, `execution_time_ms`.

Stub agents record `provider=stub`, `estimated_cost_usd=0`.

## Job queue (internal)

Workers poll PostgreSQL `run_jobs` (not Redis). Job statuses: `pending`, `processing`, `failed`, `completed`, `dead_letter`, `cancelled`. Visibility timeout reclaims stuck `processing` jobs.

## Errors

JSON body: `{ "type": "<code>", "title": "<message>" }`  
HTTP status: 401, 403, 404, 409, 422
