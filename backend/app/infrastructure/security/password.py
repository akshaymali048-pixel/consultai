"""
CONSULTAI Password Hashing
==========================
Purpose: Securely hash and verify user passwords.
Why it exists: Plain-text passwords must never be stored or logged.
Dependencies: passlib bcrypt.
Future extension: Argon2id migration path for existing users on login.
"""

from passlib.context import CryptContext

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    """Return bcrypt hash of a plaintext password."""
    return _pwd_context.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify plaintext against stored bcrypt hash."""
    return _pwd_context.verify(plain_password, password_hash)
