"""
CONSULTAI Run Routes (Phase 1.5)
================================
Purpose: HTTP endpoints for runs, SSE with replay, cancel, retry.
Why it exists: Core workflow API with production-hardened streaming.
Dependencies: RunService, RunEventPublisher, async Redis.
Future extension: Artifact download endpoints.
"""

import asyncio
import json
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id
from app.api.schemas.run import RunResponse, RunStartRequest
from app.application.runs.service import RunService
from app.config.settings import get_settings
from app.infrastructure.persistence.database import get_db
from app.infrastructure.persistence.models import RunEventModel

router = APIRouter(tags=["runs"])


@router.post(
    "/projects/{project_id}/runs",
    response_model=RunResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_run(
    project_id: UUID,
    body: RunStartRequest,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return RunService(db).start_run(project_id, user_id, body.config)


@router.get("/projects/{project_id}/runs", response_model=list[RunResponse])
def list_runs(
    project_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return RunService(db).list_runs(project_id, user_id)


@router.get("/runs/{run_id}", response_model=RunResponse)
def get_run(
    run_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return RunService(db).get_run(run_id, user_id)


@router.post("/runs/{run_id}/cancel", response_model=RunResponse)
def cancel_run(
    run_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return RunService(db).cancel_run(run_id, user_id)


@router.post("/runs/{run_id}/retry", response_model=RunResponse)
def retry_run(
    run_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return RunService(db).retry_run(run_id, user_id)


@router.get("/runs/{run_id}/stream")
async def stream_run(
    run_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
    last_event_id: str | None = Header(None, alias="Last-Event-ID"),
):
    """SSE stream with DB replay then live Redis pub/sub."""
    RunService(db).get_run(run_id, user_id)
    settings = get_settings()

    last_id = int(last_event_id) if last_event_id and last_event_id.isdigit() else 0
    replay = db.scalars(
        select(RunEventModel)
        .where(RunEventModel.run_id == run_id, RunEventModel.id > last_id)
        .order_by(RunEventModel.id)
    ).all()

    import redis.asyncio as aioredis

    redis = aioredis.from_url(str(settings.redis_url), decode_responses=True)
    pubsub = redis.pubsub()
    channel = f"{settings.run_events_channel_prefix}{run_id}"
    await pubsub.subscribe(channel)

    async def event_generator():
        try:
            yield f"event: connected\ndata: {json.dumps({'run_id': str(run_id)})}\n\n"
            for row in replay:
                data = json.dumps({"id": row.id, **row.payload})
                yield f"event: {row.event_type}\ndata: {data}\n\n"
                if row.event_type in ("run_completed", "run_failed", "run_cancelled"):
                    return
            while True:
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message and message.get("type") == "message":
                    payload = json.loads(message["data"])
                    event_name = payload.get("event", "message")
                    data = json.dumps(payload.get("data", {}))
                    yield f"event: {event_name}\ndata: {data}\n\n"
                    if event_name in ("run_completed", "run_failed", "run_cancelled"):
                        break
                await asyncio.sleep(0.3)
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.close()
            await redis.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )
