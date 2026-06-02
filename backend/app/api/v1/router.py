"""
CONSULTAI API v1 Router Aggregator
==================================
Purpose: Mount all v1 sub-routers under /v1 prefix.
Why it exists: Single import point for main.py application setup.
Dependencies: auth, workspaces, projects, runs routers.
Future extension: Versioned /v2 router; admin router.
"""

from fastapi import APIRouter

from app.api.v1 import artifacts, auth, projects, runs, usage, workspaces

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(workspaces.router)
api_router.include_router(projects.router)
api_router.include_router(runs.router)
api_router.include_router(usage.router)
api_router.include_router(artifacts.router)
