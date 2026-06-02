"""
CONSULTAI Persistence Package
=============================
Purpose: Database session management and ORM models.
Why it exists: Centralizes SQLAlchemy configuration for API and worker.
Dependencies: SQLAlchemy, PostgreSQL.
Future extension: Async engine; read replica routing.
"""

from app.infrastructure.persistence.database import SessionLocal, engine, get_db

__all__ = ["SessionLocal", "engine", "get_db"]
