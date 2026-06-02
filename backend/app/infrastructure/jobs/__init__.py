"""
CONSULTAI Job Queue Infrastructure
==================================
Purpose: Durable PostgreSQL-backed run job claiming and DLQ handling.
Why it exists: Replaces destructive Redis BLPOP per ADR-0010.
Dependencies: SQLAlchemy, RunJobModel.
Future extension: LISTEN/NOTIFY wake; priority lanes per workspace.
"""

from app.infrastructure.jobs.job_repository import JobRepository

__all__ = ["JobRepository"]
