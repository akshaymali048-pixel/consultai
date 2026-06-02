"""
CONSULTAI Run Event Publisher
=============================
Purpose: Persist events to PostgreSQL then publish to Redis for SSE.
Why it exists: Replay via run_events (Last-Event-ID) + live fan-out per ADR-0016.
Dependencies: redis client, SQLAlchemy Session optional.
Future extension: Webhook fan-out on publish.
"""

import json
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.infrastructure.persistence.models import RunEventModel
from app.infrastructure.redis.client import get_redis_client


class RunEventPublisher:
    """Persist then publish structured events for a consultation run."""

    def __init__(self, db: Session | None = None) -> None:
        self._redis = get_redis_client()
        self._prefix = get_settings().run_events_channel_prefix
        self._db = db

    def _channel(self, run_id: UUID) -> str:
        return f"{self._prefix}{run_id}"

    def publish(self, run_id: UUID, event_type: str, data: dict[str, Any]) -> int | None:
        """Persist to run_events first, then Redis. Returns event id if persisted."""
        event_id = None
        if self._db is not None:
            row = RunEventModel(run_id=run_id, event_type=event_type, payload=data)
            self._db.add(row)
            self._db.flush()
            event_id = row.id

        envelope = {"event": event_type, "data": data, "id": event_id}
        message = json.dumps(envelope)
        self._redis.publish(self._channel(run_id), message)
        return event_id
