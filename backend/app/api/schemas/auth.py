"""
CONSULTAI Auth API Schemas
==========================
Purpose: Request/response models for authentication endpoints.
Why it exists: OpenAPI documentation and input validation at HTTP boundary.
Dependencies: pydantic.
Future extension: OAuth callback schemas; MFA enrollment.
"""

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1, max_length=255)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str


class RegisterResponse(BaseModel):
    user: UserResponse
    workspace: dict
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
