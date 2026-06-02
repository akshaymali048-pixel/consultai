"""
CONSULTAI Test Fixtures
=======================
Purpose: Shared pytest fixtures for API integration tests.
Why it exists: Tests require isolated DB and FastAPI test client setup.
Dependencies: pytest, FastAPI TestClient, SQLAlchemy.
Future extension: Testcontainers PostgreSQL; Redis faker.
"""

import os

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-ci-only"
os.environ["REDIS_URL"] = "redis://localhost:6379/15"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.persistence.database import get_db
from app.infrastructure.persistence.models import Base
from app.main import app


class _FakeRedis:
    def publish(self, *args, **kwargs):
        return 1

    def pubsub(self):
        return self

    def subscribe(self, *args, **kwargs):
        pass

    def get_message(self, *args, **kwargs):
        return None

    def unsubscribe(self, *args, **kwargs):
        pass

    def close(self):
        pass


@pytest.fixture(autouse=True)
def mock_redis_client(monkeypatch):
    monkeypatch.setattr("app.infrastructure.redis.client.get_redis_client", lambda: _FakeRedis())


@pytest.fixture()
def db_engine():
    from app.agents.checkpointing import get_checkpointer

    get_checkpointer.cache_clear()
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_engine):
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_headers(client):
    res = client.post(
        "/v1/auth/register",
        json={
            "email": "founder@example.com",
            "password": "securepass123",
            "full_name": "Test Founder",
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    workspace_id = res.json()["workspace"]["id"]
    return {"Authorization": f"Bearer {token}"}, workspace_id
