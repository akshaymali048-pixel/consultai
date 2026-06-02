"""
CONSULTAI API Error Handlers
============================
Purpose: Map application exceptions to RFC 7807-style JSON responses.
Why it exists: Consistent client error handling across all routes.
Dependencies: FastAPI, application.exceptions.
Future extension: Localized error messages; error tracking IDs.
"""

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = structlog.get_logger(__name__)

from app.application.exceptions import (
    ApplicationError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach exception handlers to the FastAPI app."""

    @app.exception_handler(NotFoundError)
    async def not_found_handler(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"type": exc.code, "title": exc.message})

    @app.exception_handler(UnauthorizedError)
    async def unauthorized_handler(_: Request, exc: UnauthorizedError) -> JSONResponse:
        return JSONResponse(status_code=401, content={"type": exc.code, "title": exc.message})

    @app.exception_handler(ForbiddenError)
    async def forbidden_handler(_: Request, exc: ForbiddenError) -> JSONResponse:
        return JSONResponse(status_code=403, content={"type": exc.code, "title": exc.message})

    @app.exception_handler(ConflictError)
    async def conflict_handler(_: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"type": exc.code, "title": exc.message})

    @app.exception_handler(ValidationError)
    async def validation_handler(_: Request, exc: ValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"type": exc.code, "title": exc.message})

    @app.exception_handler(ApplicationError)
    async def app_error_handler(_: Request, exc: ApplicationError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"type": exc.code, "title": exc.message})

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled_exception",
            path=request.url.path,
            method=request.method,
        )
        return JSONResponse(
            status_code=500,
            content={"type": "internal_error", "title": "An unexpected error occurred"},
        )
