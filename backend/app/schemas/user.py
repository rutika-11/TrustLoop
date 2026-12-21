"""User profile and preference schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.auth import TokenResponse

NOTIFICATION_PREF_KEYS = {
    "notify_high_risk",
    "notify_analysis_complete",
    "notify_moderation_updates",
}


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
    """Editable user profile fields (forbids role or privilege fields)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    preferences: dict | None = None

    @field_validator("preferences")
    @classmethod
    def validate_preferences(cls, value: dict | None) -> dict | None:
        if value is None:
            return None
        for key in NOTIFICATION_PREF_KEYS:
            if key in value and not isinstance(value[key], bool):
                raise ValueError(f"Preference '{key}' must be a boolean.")
        return value
