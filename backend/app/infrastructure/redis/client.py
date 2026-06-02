"""
CONSULTAI Redis Connection Factory
==================================
Purpose: Provide a shared Redis client instance.
Why it exists: Centralizes connection URL and decode configuration.
Dependencies: redis package, app.config.settings.
Future extension: Connection pooling metrics; TLS for managed Redis.
"""

from functools import lru_cache

import redis

from app.config.settings import get_settings


@lru_cache
def get_redis_client() -> redis.Redis:
    """Return cached Redis client."""
    settings = get_settings()
    return redis.from_url(str(settings.redis_url), decode_responses=True)
