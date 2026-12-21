"""User profile and preference schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.auth import TokenResponse


class UserResponse(BaseModel):
    """Safe public representation of a user account (never exposes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    preferences: dict
    last_login_at: datetime | None = None
    created_at: datetime


class AuthSessionResponse(BaseModel):
    """Response returned on register/login containing both tokens and user profile."""

    user: UserResponse
    tokens: TokenResponse


class UpdateProfileRequest(BaseModel):
    """Editable user profile fields."""

    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    preferences: dict | None = None
