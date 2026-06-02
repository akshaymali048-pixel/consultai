"""
CONSULTAI LangGraph Checkpointer Factory
========================================
Purpose: Provide MemorySaver (dev/SQLite) or PostgresSaver (production) checkpointers.
Why it exists: Phase 1.5 resume after worker reclaim per ADR-0013.
Dependencies: langgraph checkpoint packages, database URL.
Future extension: Redis checkpointer for multi-region.
"""

from functools import lru_cache

from langgraph.checkpoint.memory import MemorySaver

from app.config.settings import get_settings


@lru_cache
def get_checkpointer():
    """Return a LangGraph checkpointer for the configured database."""
    settings = get_settings()
    if not settings.checkpointing_enabled:
        return MemorySaver()

    url = str(settings.database_url)
    if "sqlite" in url or "memory" in url:
        return MemorySaver()

    try:
        from langgraph.checkpoint.postgres import PostgresSaver

        saver = PostgresSaver.from_conn_string(url)
        saver.setup()
        return saver
    except Exception:
        return MemorySaver()
