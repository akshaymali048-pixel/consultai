"""
CONSULTAI Structured Logging
============================
Purpose: Configure structlog for JSON-friendly operational logs.
Why it exists: Production SaaS requires traceable, machine-parseable log events.
Dependencies: structlog, app.config.settings.
Future extension: OpenTelemetry trace_id injection; log shipping to Datadog.
"""

import logging
import sys

import structlog

from app.config.settings import get_settings


def configure_logging() -> None:
    """Initialize structlog and stdlib logging levels."""
    settings = get_settings()
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )
    logging.basicConfig(level=log_level)


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a bound logger for a module."""
    return structlog.get_logger(name)
