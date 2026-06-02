"""
CONSULTAI Auth Routes
=====================
Purpose: HTTP endpoints for register, login, refresh, logout, me.
Why it exists: Public and authenticated auth surface for the SaaS platform.
Dependencies: AuthService, auth schemas, FastAPI.
Future extension: Password reset; email verification; OAuth routes.
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id
from app.api.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
)
from app.application.auth.service import AuthService
from app.infrastructure.persistence.database import get_db

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    return AuthService(db).register(body.email, body.password, body.full_name)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ua = request.headers.get("user-agent")
    return AuthService(db).login(body.email, body.password, user_agent=ua)


@router.post("/refresh", response_model=TokenResponse)
def refresh(body: RefreshRequest, db: Session = Depends(get_db)):
    return AuthService(db).refresh(body.refresh_token)


@router.post("/logout", status_code=204)
def logout(body: RefreshRequest, db: Session = Depends(get_db)):
    AuthService(db).logout(body.refresh_token)


@router.get("/me")
def me(user_id=Depends(get_current_user_id), db: Session = Depends(get_db)):
    return AuthService(db).get_me(user_id)
