"""Authentication endpoints: register, login, refresh, logout."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)
from app.schemas.user import AuthSessionResponse, UserResponse
from app.services.auth_service import (
    authenticate_user,
    register_user,
    revoke_refresh_token,
    rotate_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new TrustLoop user account",
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Create a user with Argon2 password hashing and issue JWT + refresh tokens."""
    user, tokens = register_user(db, payload)
    return AuthSessionResponse(
        user=UserResponse.model_validate(user),
        tokens=tokens,
    )


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    summary="Authenticate and obtain JWT session tokens",
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Verify credentials and issue a new JWT access + rotating refresh token pair."""
    user, tokens = authenticate_user(db, payload)
    return AuthSessionResponse(
        user=UserResponse.model_validate(user),
        tokens=tokens,
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate refresh token for a new token pair",
)
def refresh(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Revoke the provided refresh token and issue a fresh pair."""
    return rotate_refresh_token(db, payload.refresh_token)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke refresh token and log out",
)
def logout(
    payload: LogoutRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Revoke the supplied refresh token if present."""
    revoke_refresh_token(db, payload.refresh_token)
    return MessageResponse(message="Logged out successfully.")
