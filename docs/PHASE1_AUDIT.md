# CONSULTAI Phase 1 — Codebase Audit

**Audit date:** 2026-06-01  
**Scope:** Phase 1 foundation only (stub agents, no LLM, no Phase 2 agents)  
**Auditor perspective:** Principal engineer review before Phase 2 (real agents + parallel graph)

---

## Executive summary

| Metric | Value |
|--------|-------|
| **Overall Phase 1 score** | **7.2 / 10** |
| **Production-readiness** | **4.5 / 10** (intentionally a foundation, not GA) |
| **Maintainability (junior-friendly)** | **8 / 10** |
| **Scale-readiness** | **5 / 10** |

Phase 1 delivers what it promised: a **credible SaaS skeleton** with clean layering, JWT auth, multi-tenant workspaces, run lifecycle, Redis queue/worker split, LangGraph wiring, and stub agents. The main gaps are **operational hardening** (idempotency, cancel semantics, observability), **unused abstractions** (domain entities, Chroma), and **frontend/API integration** (SSE unused, sync poll only).

**Verdict:** Safe to proceed to Phase 2 after addressing the **P0 refactor list** in [§15](#15-priority-refactors-before-phase-2).

---

## Scoring rubric

| Score | Meaning |
|-------|---------|
| 9–10 | Production-grade; minimal debt |
| 7–8 | Solid foundation; known gaps documented |
| 5–6 | Works but meaningful debt or risk |
| 3–4 | Misleading or fragile; refactor soon |
| 1–2 | Broken or harmful |

---

## 1. Monorepo & DevOps

**Files:** `docker-compose.yml`, `Makefile`, `.env.example`, `backend/Dockerfile`, `frontend/Dockerfile`

### What is good?
- Clear service boundaries (postgres, redis, api, worker, web) aligned with ADR-0002.
- `.env.example` documents all knobs including `AGENT_EXECUTION_MODE=stub`.
- Multi-stage backend Dockerfile with separate `api` and `worker` targets.
- Chroma behind Compose `profile: full` — optional, not forced on every dev.

### What is over-engineered?
- **Chroma in compose at all** for Phase 1 — no code path uses it; adds cognitive load for juniors.
- **Frontend Dockerfile** expects `standalone` build but no `package-lock.json` committed — reproducible builds are weak.

### What is under-engineered?
- No **healthcheck dependencies** wiring api/worker to migrated DB (worker can start before `alembic upgrade`).
- No **init container** or migration job in Compose.
- Missing `.dockerignore` files → larger build context, slower CI.
- No CI workflow (GitHub Actions) for lint/test/migrate dry-run.

### Technical debt
| Item | Severity |
|------|----------|
| Secrets in plain `.env` | Medium (OK for local only) |
| `web` bind-mount commented as read-only but incomplete local dev story | Low |
| Python version drift (`requires-python >=3.11` vs architecture doc 3.12) | Low |

### Refactor before Phase 2
- Add `docker compose` **migrate** one-shot service or document mandatory `make migrate`.
- Remove Chroma from default dev path or add `COMPOSE_PROFILES` note in README only.
- Commit `package-lock.json` / `uv.lock` for frontend and backend.

### Unnecessary abstractions
- None significant at DevOps layer.

### Patterns that fail at scale
- **Single Redis list** without visibility timeout → duplicate processing if worker crashes after pop (BLPOP is destructive).
- **No graceful worker shutdown** → in-flight runs aborted mid-graph.

### Score: **7 / 10**

---

## 2. Documentation & ADRs

**Files:** `docs/ARCHITECTURE.md`, `docs/API.md`, `docs/DEVELOPER_GUIDE.md`, `docs/adr/*`, `README.md`

### What is good?
- Nine ADRs cover real decisions (monorepo, worker split, stub agents, SSE).
- Developer guide maps request/DB/agent flows — rare in early-stage repos.
- File header comments (purpose/why/deps/future) aid onboarding.

### What is over-engineered?
- **ARCHITECTURE.md** describes Phase 2/3 systems (K8s, exports, full 7-agent graph) that do not exist in code — juniors may assume they are implemented.
- Overlap between ARCHITECTURE, API.md, and DEVELOPER_GUIDE (acceptable if cross-linked; currently light cross-linking).

### What is under-engineered?
- No **runbook** for incidents (stuck `running`, Redis down).
- No **OpenAPI export** committed as artifact (`openapi.json`).
- ADR index lacks status column (Accepted vs Superseded).

### Technical debt
| Item | Severity |
|------|----------|
| Architecture doc status says "implemented" but Chroma/RAG are not | Medium |
| No versioning policy for `graph_version` string | Low |

### Refactor before Phase 2
- Add `docs/RUNBOOK.md` (1 page: stuck runs, worker, DB).
- Mark Phase 2/3 sections in ARCHITECTURE as "planned" explicitly.

### Unnecessary abstractions
- None.

### Patterns that fail at scale
- Docs drifting from code without CI check (no contract tests on API paths).

### Score: **8.5 / 10**

---

## 3. Domain layer

**Files:** `backend/app/domain/enums.py`, `entities.py`

### What is good?
- `StrEnum` for `AgentType`, `RunStatus`, etc. — prevents string drift across ORM, API, graph.
- `PHASE1_AGENT_SEQUENCE` centralizes pipeline order.

### What is over-engineered?
- **`entities.py` dataclasses are unused** — repositories and services return ORM models / dicts only. Pure ceremony today.

### What is under-engineered?
- No domain **invariants** (e.g. `ConsultationRun.can_transition_to()`).
- No value objects for `Email`, `Slug` — validation scattered in services.

### Technical debt
| Item | Severity |
|------|----------|
| Dead `entities.py` | Low–Medium |
| Enum defined for all 7 agents but only 3 active | Low (forward-compatible) |

### Refactor before Phase 2
- Either **wire entities** as return types from repositories or **delete** `entities.py` until needed.
- Add `RunStateMachine` helper for allowed status transitions.

### Unnecessary abstractions
- **`domain/entities.py`** — unnecessary in Phase 1.

### Patterns that fail at scale
- Business rules only in services without shared state machine → inconsistent status updates under concurrency.

### Score: **6 / 10**

---

## 4. Application layer (use cases)

**Files:** `application/auth/service.py`, `workspaces/service.py`, `projects/service.py`, `runs/service.py`, `exceptions.py`

### What is good?
- Thin API routes; services own transactions (`commit()` explicit).
- Workspace access check pattern (`_ensure_project_access`) is consistent.
- Refresh token rotation on refresh endpoint.
- Audit logging on register and run start.
- Typed application exceptions mapped in `api/errors.py`.

### What is over-engineered?
- **AuditRepository** used sparingly — only a few events; could be inline until compliance needs grow (borderline OK).
- Duplicate `_slugify` in `AuthService` and `WorkspaceService`.

### What is under-engineered?
- **No workspace member invite/list API** despite `workspace_members` table.
- **No RBAC enforcement** beyond binary `user_has_access` — `UserRole` exists but is not checked on mutations.
- **`start_run` concurrency guard** loads all runs for project into memory — should be DB query `WHERE status IN (...) LIMIT 1`.
- **Cancel does not stop worker** — run marked cancelled but worker may still complete graph.
- **No idempotency key** on `POST /runs` — double-click creates duplicate runs if first leaves `queued` quickly.
- Services return **raw dicts** instead of Pydantic or entities — typing weak for Phase 2.

### Technical debt
| Item | Severity |
|------|----------|
| Cancel vs worker race | High |
| Active-run check inefficient | Medium |
| RBAC not enforced | Medium |
| Dict responses | Low |

### Refactor before Phase 2
- DB-level partial unique index or `SELECT FOR UPDATE` on active runs per project.
- Propagate **cancellation token** via Redis flag worker checks between nodes.
- Extract shared `slugify` util; add `require_role(workspace, min_role)` decorator/helper.

### Unnecessary abstractions
- None critical; service-per-aggregate is appropriate.

### Patterns that fail at scale
- **Optimistic “one active run”** without locking → two API instances can enqueue two runs.
- **No outbox pattern** — DB commit then Redis enqueue is not atomic → orphaned `queued` runs if Redis fails after commit.

### Score: **7 / 10**

---

## 5. Infrastructure — persistence

**Files:** `models.py`, `database.py`, `repositories.py`, `alembic/versions/001_initial_schema.py`

### What is good?
- Complete schema for Phase 1: users, workspaces, projects, runs, executions, artifacts, refresh tokens, audit.
- JSONB + structured artifact storage — good for LLM outputs in Phase 2.
- `_json_type()` / `_inet_type()` variants for SQLite tests — pragmatic.
- `RunRepository._seed_executions` pre-creates agent rows — UI can show pipeline before worker starts.
- Alembic initial migration matches models (single source via `Base.metadata`).

### What is over-engineered?
- **`audit_events` table** for Phase 1 volume — fine if ADR mandates compliance path; otherwise early.
- **12 artifact enum values** when Phase 1 produces ~4 types.

### What is under-engineered?
- No **soft delete** on projects/workspaces.
- No **indexes** on `users.email` beyond unique constraint (OK); missing index on `consultation_runs.created_by` for user history.
- **Large `content_markdown` in Postgres** — will bloat DB at scale; no S3 offload.
- **Sync SQLAlchemy only** — blocks worker thread during I/O; acceptable for Phase 1, not for high concurrency.
- Repositories **instantiated per service** — no interface protocols for testing (uses concrete classes).

### Technical debt
| Item | Severity |
|------|----------|
| ORM models leaked to application layer | Medium |
| No migration for LangGraph checkpointer tables | Medium (Phase 2) |
| Artifact storage in-row | High at scale |

### Refactor before Phase 2
- Introduce **repository protocols** (`Protocol`) for `RunRepository` if testing with fakes.
- Plan `storage_key` + object store for artifacts > N KB.
- Add `checkpoint_id` usage or drop column until LangGraph Postgres checkpointer lands.

### Unnecessary abstractions
- None in persistence itself.

### Patterns that fail at scale
- **One DB connection per worker job** without pool tuning under many workers.
- **N+1 queries** when listing projects with latest run (not implemented yet but likely soon).
- **Postgres ENUM migrations** are painful — acceptable early, costly at 10+ enum changes.

### Score: **7.5 / 10**

---

## 6. Infrastructure — security (JWT & passwords)

**Files:** `security/password.py`, `security/jwt.py`, `refresh_tokens` model, `api/deps.py`

### What is good?
- bcrypt via passlib; passwords not logged.
- Refresh tokens stored **hashed** (SHA-256); family id for rotation.
- Short access token TTL (15 min) configurable.
- Bearer dependency on protected routes.

### What is over-engineered?
- None for Phase 1.

### What is under-engineered?
- **HS256 symmetric secret** — fine locally; production needs RS256/KMS (noted in ADR).
- **No rate limiting** on login/register (documented in architecture, not implemented).
- **No token blocklist** for access JWT on logout (only refresh revoked).
- **`get_current_user` vs `get_current_user_id`** — inconsistent use (only id used).
- Email case normalization only on write; no verification flow.

### Technical debt
| Item | Severity |
|------|----------|
| JWT in localStorage on frontend | High (XSS) |
| No rate limits | Medium |
| SHA-256 for refresh token hash (OK; bcrypt would be slower but fine) | Low |

### Refactor before Phase 2
- Redis sliding-window rate limit middleware.
- Consider httpOnly cookie strategy for refresh token.

### Unnecessary abstractions
- None.

### Patterns that fail at scale
- Single `JWT_SECRET_KEY` across all API replicas without rotation story.
- Refresh token table unbounded growth without cleanup job.

### Score: **6.5 / 10**

---

## 7. Infrastructure — Redis (queue & events)

**Files:** `redis/client.py`, `queue.py`, `events.py`

### What is good?
- Simple mental model: list queue + pub/sub channels.
- Channel-per-run isolation for SSE.
- `@lru_cache` on Redis client — one pool per process.

### What is over-engineered?
- None for current scale.

### What is under-engineered?
- **No job acknowledgment** — BLPOP removes job; crash = lost job unless run stays `queued`/`running` forever.
- **No visibility timeout / retry queue / DLQ**.
- **No message schema version** on queue payload.
- SSE: **blocking `get_message` in async generator** — blocks event loop thread pool indirectly; fragile under load.
- **No Redis connection retry** on startup.

### Technical debt
| Item | Severity |
|------|----------|
| Lost jobs on worker crash | High |
| Fire-and-forget publish with no subscriber | Low |

### Refactor before Phase 2
- Use **BRPOPLPUSH** or Redis Streams with consumer groups.
- Or PostgreSQL `FOR UPDATE SKIP LOCKED` job table as source of truth (many SaaS do this).

### Unnecessary abstractions
- Splitting `queue.py` and `events.py` is justified — keep.

### Patterns that fail at scale
- Pub/sub is **fire-and-forget** — SSE clients miss events if disconnected (no replay / `Last-Event-ID`).
- Single global queue — noisy neighbor across large workspaces without per-tenant queues.

### Score: **5.5 / 10**

---

## 8. API layer (FastAPI)

**Files:** `main.py`, `api/v1/*`, `api/schemas/*`, `api/deps.py`, `api/errors.py`

### What is good?
- OpenAPI auto-generated; RESTful resource layout.
- RFC 7807-style error shape (`type`, `title`).
- 202 on run start — correct semantics.
- CORS configurable via settings.
- SSE endpoint exists for future UI.

### What is over-engineered?
- **Separate schema files** for every resource — correct for public API; slightly heavy for internal-only Phase 1 (still worth keeping).

### What is under-engineered?
- **SSE not used by frontend** — dead feature from product view.
- **No pagination** on project/run lists.
- **No `GET /artifacts/{id}`** despite architecture doc.
- **No request ID / correlation ID** middleware.
- **Sync route handlers** with blocking Redis in async SSE route.
- **RunResponse schema** lacks `executions` in list endpoints but model allows optional — inconsistent OpenAPI.
- **No API versioning** beyond `/v1` prefix (acceptable early).

### Technical debt
| Item | Severity |
|------|----------|
| SSE/async Redis blocking | Medium |
| Missing artifact endpoints | Medium |

### Refactor before Phase 2
- `async def stream_run` with `redis.asyncio` or thread pool wrapper.
- Add artifact read endpoints; wire dashboard to EventSource.

### Unnecessary abstractions
- None.

### Patterns that fail at scale
- **One SSE connection per run per API instance** tied to Redis pub/sub — K8s with many API pods requires all workers publish events all subscribers see (Redis solves this) but **connection count** explodes.
- No CDN/cache headers on static; API only.

### Score: **7 / 10**

---

## 9. Agents — interfaces, schemas, stubs

**Files:** `agents/interfaces/base_agent.py`, `agents/schemas/*`, `agents/implementations/stub_agents.py`

### What is good?
- **`BaseAgent` + `AgentContext` + `AgentResult`** — correct extension point for LLM agents.
- Pydantic output schemas per agent — Phase 2 structured output ready.
- Stubs produce **real artifacts** (BRD, architecture, CTO) — E2E testable without API keys.
- `validate_output()` on base class — single validation path.

### What is over-engineered?
- **`Generic[TOutput]` on BaseAgent** — slight complexity for stubs; pays off in Phase 2.
- **`messages: Annotated[list, add_messages]`** in state — unused in Phase 1 graph (LangChain message history reserved).

### What is under-engineered?
- **No agent registry/DI** — `get_stub_agent()` is a hardcoded dict.
- **No token budget / timeout** per agent.
- **No streaming chunks** (`agent_chunk` events never emitted).
- CTO stub does not actually **cross-validate** prior outputs (claims to; logic empty).

### Technical debt
| Item | Severity |
|------|----------|
| `llm` mode raises NotImplementedError | Expected |
| Stub labeled `[STUB]` but no UI badge | Low |

### Refactor before Phase 2
- `AgentRegistry` with factory by `AgentType` + mode.
- Implement `LLMAgentExecutor` implementing `BaseAgent`.
- Emit `agent_chunk` during streaming for SSE.

### Unnecessary abstractions
- None — this is the right amount for a multi-agent product.

### Patterns that fail at scale
- **Synchronous `execute()`** — one thread per agent call; LLM I/O needs async or thread pool at scale.

### Score: **8 / 10**

---

## 10. Agents — LangGraph & execution engine

**Files:** `agents/graph/phase1_graph.py`, `agents/state/consultation_state.py`, `agents/engine/execution_engine.py`

### What is good?
- LangGraph used for **real topology** (not fake loop) — Phase 2 parallel branches fit naturally.
- Engine owns DB + events + agent calls — single place to debug runs.
- Per-node execution rows updated — observable pipeline.
- Partial failure captured in `errors` list → `PARTIAL` status.
- `checkpoint_id` column reserved on executions.

### What is over-engineered?
- **LangGraph for a linear 3-node stub pipeline** — a simple `for agent in sequence` would suffice for Phase 1 only. **Justified** by Phase 2 parallel graph (ADR-0004) — not truly over-engineered if Phase 2 is imminent.
- **Rebuilding graph on every `execute()`** — `build_phase1_graph` + `compile()` per run — overhead negligible for stubs, wasteful with heavy graphs.

### What is under-engineered?
- **No LangGraph checkpointer configured** — `checkpoint_id` never set; resume after crash not possible.
- **No retry logic** despite `retry_count` / `max_retries` columns.
- **Engine commits multiple times per run** — partial DB visibility mid-graph.
- **Cancel flag not checked** between nodes.
- **`messages` in state unused**.
- Graph phase hardcoded to Phase 1 agents in engine (`PHASE1_AGENTS`) — not driven by `run.phase` / `run.config`.

### Technical debt
| Item | Severity |
|------|----------|
| No checkpointer | High for production |
| No retry | High |
| Multi-commit per run | Medium |
| Compiled graph per job | Low |

### Refactor before Phase 2
- Postgres or Redis LangGraph checkpointer.
- Retry wrapper node or tenacity around `agent.execute()`.
- Single transaction per node OR explicit saga/outbox.
- Read agent list from `run.config` / `graph_version` registry.

### Unnecessary abstractions
- **`ingest` and `finalize` nodes** — no-op passthrough; could merge until they do real work (minor).

### Patterns that fail at scale
- **Long-running graph holds DB session open** entire run — connection pool starvation.
- **No horizontal partition** of runs — one worker process per job is OK until thousands of concurrent runs.
- In-memory `compiled.invoke` — no distributed graph state without checkpointer.

### Score: **6.5 / 10**

---

## 11. Worker process

**Files:** `backend/app/worker/main.py`

### What is good?
- Minimal loop — easy to read.
- Structured logging on start and job receive.
- Separate process from API — correct deployment unit.

### What is over-engineered?
- None.

### What is under-engineered?
- **Single-threaded sequential jobs** — one run at a time per worker instance.
- **No graceful shutdown** (SIGTERM handler).
- **No health endpoint** for orchestrators.
- **Swallows job-level exceptions** and continues — good, but run may stay `running` if engine fails before status update.
- **No concurrency limit** per workspace.

### Technical debt
| Item | Severity |
|------|----------|
| Stuck `running` on crash | High |
| No multi-job concurrency config | Medium |

### Refactor before Phase 2
- `try/finally` in `process_job` to mark run `failed` on unhandled exception.
- Configurable worker concurrency (asyncio or process pool).
- SIGTERM: finish current node then exit.

### Unnecessary abstractions
- None.

### Patterns that fail at scale
- **Polling sleep loop** + BLPOP timeout — fine at low volume; at high volume use blocking workers only.
- Cannot scale workers without **duplicate job delivery** protection (see Redis section).

### Score: **6 / 10**

---

## 12. Frontend (Next.js)

**Files:** `frontend/src/app/*`, `lib/api-client.ts`, `lib/auth.ts`, `components/ui/*`

### What is good?
- Clean pages: landing, login, register, dashboard.
- Centralized `api-client` — easy to extend.
- shadcn-style primitives — consistent UI path.
- `output: standalone` for Docker.

### What is over-engineered?
- None significant.

### What is under-engineered?
- **No SSE consumer** — polls `getRun` once after start; misses in-progress UX.
- **No error boundaries** or toast feedback.
- **No refresh token rotation** on 401.
- **No middleware** route protection — auth check only in `useEffect`.
- **No workspace switcher** despite multi-workspace in `/me`.
- **No artifact viewer**.
- Missing `package-lock.json` — install drift risk.

### Technical debt
| Item | Severity |
|------|----------|
| Tokens in localStorage | High |
| Client-side-only auth guard | Medium |

### Refactor before Phase 2
- `EventSource` on `/runs/{id}/stream`.
- Next.js `middleware.ts` for protected routes.
- Auto-refresh access token.

### Unnecessary abstractions
- None.

### Patterns that fail at scale
- **Client-side polling** does not scale; SSE/WebSocket required for live agent UX.

### Score: **5.5 / 10**

---

## 13. Testing

**Files:** `backend/tests/*`

### What is good?
- Covers auth, projects, stub agents, full execution engine.
- SQLite + Redis mocks — fast CI potential.
- Engine integration test proves 3 agents complete.

### What is over-engineered?
- None.

### What is under-engineered?
- **No worker/queue integration test** (even with fakeredis).
- **No SSE test**.
- **No tenancy negative tests** (user A cannot read user B project).
- **No cancel semantics test**.
- **6 tests total** — low coverage for repo size.
- Frontend **zero tests**.

### Technical debt
| Item | Severity |
|------|----------|
| Low coverage | Medium |
| Tests use SQLite not Postgres — enum/JSONB divergence risk | Low |

### Refactor before Phase 2
- Add forbidden-access tests; fakeredis queue round-trip; optional Testcontainers Postgres job.

### Score: **6 / 10**

---

## 14. Cross-cutting concerns

| Concern | Status | Score |
|---------|--------|-------|
| Structured logging | structlog configured | 7/10 |
| Config management | Pydantic settings | 8/10 |
| Observability (metrics/tracing) | Missing | 2/10 |
| Rate limiting | Missing | 2/10 |
| Chroma / RAG | Config only, unused | N/A |
| Multi-tenancy isolation | workspace_id checks | 7/10 |
| Header comments on files | Consistent | 9/10 |

---

## 15. Priority refactors before Phase 2

### P0 (blockers for real agents + reliability)
1. **Job reliability** — Redis Streams or DB outbox; mark run `failed` on worker crash.
2. **Cancellation** — Redis cancel flag + engine checks between nodes.
3. **LangGraph checkpointer** — resume partial runs.
4. **Agent retry** — use `max_retries` columns.
5. **Transactional outbox** — DB commit + enqueue atomicity.
6. **SSE in frontend** + `agent_chunk` events from LLM streaming.

### P1 (should do early Phase 2)
7. `AgentRegistry` + `LLMAgent` implementing `BaseAgent`.
8. RBAC on write operations (`admin` vs `viewer`).
9. Rate limiting on auth and run creation.
10. Remove or implement `domain/entities.py`.
11. Active-run guard via DB constraint or `FOR UPDATE`.
12. Expand tests: tenancy, queue, cancel.

### P2 (before production GA)
13. Artifact offload to S3.
14. RS256 JWT + httpOnly refresh cookies.
15. Async worker I/O or connection-per-node DB sessions.
16. Observability: OpenTelemetry, request IDs.
17. Pagination and artifact API.

---

## 16. Component scorecard

| Component | Score | One-line summary |
|-----------|-------|------------------|
| Monorepo & DevOps | 7.0 | Good Compose split; weak migrate story & job durability |
| Documentation & ADRs | 8.5 | Excellent for juniors; architecture ahead of code |
| Domain layer | 6.0 | Enums good; entities dead code |
| Application services | 7.0 | Clean use cases; cancel/RBAC/outbox gaps |
| Persistence | 7.5 | Solid schema; scale storage concerns |
| Security | 6.5 | JWT refresh OK; rate limits & XSS path weak |
| Redis | 5.5 | Simple but loses jobs; SSE blocking |
| API (FastAPI) | 7.0 | REST good; SSE/artifacts incomplete |
| Agent contracts & stubs | 8.0 | Best extension point in codebase |
| LangGraph & engine | 6.5 | Right tool; checkpointer/retry missing |
| Worker | 6.0 | Works; crash safety & concurrency weak |
| Frontend | 5.5 | MVP UI; no SSE, weak auth guard |
| Testing | 6.0 | Core paths only |
| **Overall Phase 1** | **7.2** | Strong skeleton, not production-ready |

---

## 17. What to keep unchanged (do not refactor)

These are **good bets** — do not rip out before Phase 2:

1. **Clean architecture folder layout** (`domain` / `application` / `infrastructure` / `api` / `agents`).
2. **`BaseAgent` interface** and Pydantic per-agent schemas.
3. **Separate API and worker processes**.
4. **Workspace as tenant boundary**.
5. **Pre-seeded `agent_executions` rows**.
6. **ADR practice** and developer guide.
7. **Stub agents** for CI (keep alongside LLM mode flag).

---

## 18. Abstractions summary

| Abstraction | Verdict |
|-------------|---------|
| `domain/entities.py` | **Remove or wire** — unnecessary today |
| LangGraph for 3 linear stubs | **Keep** — pays off in Phase 2 parallel graph |
| `ingest` / `finalize` no-op nodes | **Optional trim** |
| `AuditRepository` | **Keep** — low cost, compliance path |
| Chroma in docker/settings | **Defer** until RAG Phase |
| Duplicate API schemas + agent schemas | **Keep** — different boundaries |
| Repository classes | **Keep** — add Protocols if testing needs |
| `messages` in ConsultationState | **Keep** for LLM history in Phase 2 |

---

## 19. Scale failure modes (cheat sheet)

| At 10× users | At 100× users | At 1000× users |
|--------------|---------------|----------------|
| Redis queue loss hurts | DB bloat from markdown artifacts | Connection pool exhaustion |
| Duplicate runs possible | SSE connection storm | Tenant noisy-neighbor on single queue |
| Stuck `running` manual fix | Enum migration pain | Need K8s HPA + separate read replicas |

---

*This audit reflects the codebase as of Phase 1 foundation. Re-run after Phase 2 LLM integration and parallel graph merge.*
