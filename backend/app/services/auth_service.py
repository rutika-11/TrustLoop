"""Authentication business logic: register, login, refresh rotation, and logout."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.system import AuditLog
from app.models.user import RefreshToken, User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse


def _issue_session_tokens(db: Session, user: User) -> TokenResponse:
    """Create a JWT access token and persist a new hashed refresh token."""
    access_token, expires_in = create_access_token(user_id=user.id, role=user.role)
    raw_refresh, refresh_hash, refresh_expires = generate_refresh_token()

    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=refresh_expires,
        )
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=expires_in,
    )


def register_user(db: Session, payload: RegisterRequest) -> tuple[User, TokenResponse]:
    """Create a standard user account and issue initial session tokens."""
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise ConflictError("An account with this email already exists.")

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role="user",
        is_active=True,
        preferences={
            "email_alerts": True,
            "show_provenance_badges": True,
            "notify_high_risk": True,
            "notify_analysis_complete": False,
            "notify_moderation_updates": True,
        },
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("An account with this email already exists.") from exc

    tokens = _issue_session_tokens(db, user)
    db.add(
        AuditLog(
            actor_id=user.id,
            action="user.registered",
            resource_type="user",
            resource_id=str(user.id),
            details={"email": user.email},
        )
    )
    db.commit()
    db.refresh(user)
    return user, tokens


def authenticate_user(db: Session, payload: LoginRequest) -> tuple[User, TokenResponse]:
    """Verify user credentials and issue a fresh token pair."""
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AuthenticationError("Invalid email or password.")
    if not user.is_active:
        raise AuthenticationError("This account is disabled.")

    user.last_login_at = datetime.now(timezone.utc)
    tokens = _issue_session_tokens(db, user)
    db.add(
        AuditLog(
            actor_id=user.id,
            action="user.login",
            resource_type="user",
            resource_id=str(user.id),
            details={},
        )
    )
    db.commit()
    db.refresh(user)
    return user, tokens


def rotate_refresh_token(db: Session, raw_refresh_token: str) -> TokenResponse:
    """Validate, revoke, and rotate an active refresh token."""
    token_hash = hash_token(raw_refresh_token)
    stored = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if stored is None or stored.revoked_at is not None:
        raise AuthenticationError("Invalid or revoked refresh token.")

    expires_at = stored.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        raise AuthenticationError("Refresh token has expired.")

    user = db.get(User, stored.user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("User account is unavailable.")

    stored.revoked_at = datetime.now(timezone.utc)
    tokens = _issue_session_tokens(db, user)
    db.commit()
    return tokens


def revoke_refresh_token(db: Session, raw_refresh_token: str | None) -> None:
    """Revoke a refresh token if supplied and active."""
    if not raw_refresh_token:
        return
    token_hash = hash_token(raw_refresh_token)
    stored = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if stored is not None and stored.revoked_at is None:
        stored.revoked_at = datetime.now(timezone.utc)
        db.commit()
