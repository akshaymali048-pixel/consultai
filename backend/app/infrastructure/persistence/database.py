"""
CONSULTAI Database Session Factory
==================================
Purpose: Create SQLAlchemy engine and request-scoped DB sessions.
Why it exists: FastAPI dependency injection requires a session lifecycle per request.
Dependencies: SQLAlchemy, app.config.settings.
Future extension: Connection pooling via PgBouncer; read/write routing.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import get_settings

def _create_engine():
    settings = get_settings()
    url = settings.database_url
    kwargs: dict = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = 10
        kwargs["max_overflow"] = 20
    return create_engine(url, **kwargs)


engine = _create_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and ensure cleanup after request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
