"""
CONSULTAI Security Infrastructure
=================================
Purpose: Password hashing and JWT token utilities.
Why it exists: Auth concerns isolated from use cases and HTTP layer.
Dependencies: passlib, python-jose.
Future extension: RS256 keys; OAuth token validation.
"""

from app.infrastructure.security.jwt import create_access_token, decode_access_token
from app.infrastructure.security.password import hash_password, verify_password

__all__ = [
    "hash_password",
    "verify_password",
    "create_access_token",
    "decode_access_token",
]
