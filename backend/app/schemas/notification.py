"""Pydantic v2 schemas for user notifications."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class NotificationResponse(BaseModel):
    """Single user-scoped in-app notification."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_type: str | None = None
    severity: str
    title: str
    body: str
    link_path: str | None = None
    is_read: bool
    created_at: datetime


class NotificationListResponse(BaseModel):
    """Paginated/filtered notification list with unread summary."""

    items: list[NotificationResponse]
    total: int
    unread_count: int


class MarkAllReadResponse(BaseModel):
    """Result of marking all user notifications as read."""

    updated_count: int
    unread_count: int
