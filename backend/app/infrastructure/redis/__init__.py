"""
CONSULTAI Redis Client Package
==============================
Purpose: Queue and pub/sub adapters for run jobs and SSE events.
Why it exists: Decouples API from worker; enables real-time streaming.
Dependencies: redis-py, app.config.settings.
Future extension: Redis Cluster; dedicated pub/sub connection pool.
"""

from app.infrastructure.redis.client import get_redis_client
from app.infrastructure.redis.queue import RunJobQueue  # deprecated: use JobRepository
from app.infrastructure.redis.events import RunEventPublisher

__all__ = ["get_redis_client", "RunJobQueue", "RunEventPublisher"]
