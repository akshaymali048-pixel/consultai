"""
CONSULTAI Run Job Queue (DEPRECATED — Phase 1.5)
================================================
Purpose: Legacy Redis list queue (Phase 1).
Why it exists: Retained for reference only; replaced by PostgreSQL `run_jobs`.
Dependencies: redis client.
Future extension: Remove after migration backfill verified in production.
"""

import json
from uuid import UUID

from app.config.settings import get_settings
from app.infrastructure.redis.client import get_redis_client


class RunJobQueue:
    """FIFO queue for consultation run execution jobs."""

    def __init__(self) -> None:
        self._redis = get_redis_client()
        self._key = get_settings().run_queue_key

    def enqueue(self, run_id: UUID, project_id: UUID, workspace_id: UUID) -> None:
        """Push a run job payload onto the queue."""
        payload = json.dumps(
            {
                "run_id": str(run_id),
                "project_id": str(project_id),
                "workspace_id": str(workspace_id),
            }
        )
        self._redis.rpush(self._key, payload)

    def dequeue_blocking(self, timeout_seconds: int = 5) -> dict | None:
        """Block-pop next job; returns None on timeout."""
        result = self._redis.blpop(self._key, timeout=timeout_seconds)
        if result is None:
            return None
        _, raw = result
        return json.loads(raw)
