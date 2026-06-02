"""
CONSULTAI JWT Utilities
=======================
Purpose: Create and validate access JWTs for API authentication.
Why it exists: Stateless auth enables horizontal API scaling.
Dependencies: python-jose, app.config.settings.
Future extension: RS256; custom claims for workspace default; JWKS endpoint.
"""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from jose import JWTError, jwt

from app.config.settings import get_settings


def create_access_token(
    user_id: UUID,
    email: str,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Issue a short-lived access JWT."""
    settings = get_settings()
    expire = datetime.now(UTC) + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "email": email,
        "exp": expire,
        "iat": datetime.now(UTC),
        "type": "access",
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate access JWT; raises JWTError on failure."""
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
    )
    if payload.get("type") != "access":
        raise JWTError("Invalid token type")
    return payload
