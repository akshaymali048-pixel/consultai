"""
CONSULTAI FastAPI Application Entry Point
=========================================
Purpose: Bootstrap FastAPI app with middleware, CORS, routes, and health check.
Why it exists: Uvicorn serves this module as the API process.
Dependencies: FastAPI, api router, logging, settings.
Future extension: OpenTelemetry instrumentation; lifespan hooks for Redis pool.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.errors import register_exception_handlers
from app.api.v1.router import api_router
from app.config.logging import configure_logging
from app.config.settings import get_settings
from app.infrastructure.persistence.database import engine
from app.infrastructure.redis.client import get_redis_client

configure_logging()
settings = get_settings()

app = FastAPI(
    title="CONSULTAI API",
    description="Multi-Agent AI Software Consulting Platform",
    version="0.1.0",
    docs_url="/docs" if settings.expose_openapi else None,
    redoc_url="/redoc" if settings.expose_openapi else None,
    openapi_url="/openapi.json" if settings.expose_openapi else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)
app.include_router(api_router, prefix="/v1")


@app.get("/health")
def health():
    """Liveness probe for orchestrators."""
    return {"status": "ok", "environment": settings.environment}


@app.get("/health/ready")
def health_ready():
    """Readiness probe — verifies Postgres and Redis connectivity."""
    checks: dict[str, str] = {}
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {exc}"

    try:
        get_redis_client().ping()
        checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error: {exc}"

    healthy = all(value == "ok" for value in checks.values())
    body = {
        "status": "ready" if healthy else "degraded",
        "environment": settings.environment,
        "checks": checks,
    }
    return JSONResponse(status_code=200 if healthy else 503, content=body)


@app.get("/")
def root():
    payload = {"service": "consultai-api", "version": "0.1.0"}
    if settings.expose_openapi:
        payload["docs"] = "/docs"
    return payload
