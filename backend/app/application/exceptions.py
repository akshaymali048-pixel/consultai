"""
CONSULTAI Application Exceptions
================================
Purpose: Typed errors raised by use cases for API layer mapping.
Why it exists: Avoid generic exceptions leaking domain semantics to HTTP.
Dependencies: None.
Future extension: Error codes for i18n; retryable flag per exception type.
"""


class ApplicationError(Exception):
    """Base application-layer error."""

    def __init__(self, message: str, code: str = "application_error") -> None:
        self.message = message
        self.code = code
        super().__init__(message)


class NotFoundError(ApplicationError):
    def __init__(self, resource: str) -> None:
        super().__init__(f"{resource} not found", code="not_found")


class ConflictError(ApplicationError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="conflict")


class UnauthorizedError(ApplicationError):
    def __init__(self, message: str = "Unauthorized") -> None:
        super().__init__(message, code="unauthorized")


class ForbiddenError(ApplicationError):
    def __init__(self, message: str = "Forbidden") -> None:
        super().__init__(message, code="forbidden")


class ValidationError(ApplicationError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="validation_error")
