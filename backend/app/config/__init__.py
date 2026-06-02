"""
CONSULTAI Configuration Package
===============================
Purpose: Centralize settings and logging configuration.
Why it exists: Single source of truth for environment-driven behavior.
Dependencies: pydantic-settings, structlog.
Future extension: Feature flags service; secrets manager integration.
"""

from app.config.settings import get_settings

__all__ = ["get_settings"]
