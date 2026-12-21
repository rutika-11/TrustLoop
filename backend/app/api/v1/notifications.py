"""User-specific in-app notifications API endpoints."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.notification import (
    MarkAllReadResponse,
    NotificationListResponse,
    NotificationResponse,
)
from app.services.notification_service import (
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get(
    "",
    response_model=NotificationListResponse,
    summary="List notifications for the authenticated user",
)
def get_my_notifications(
    unread_only: bool = Query(default=False),
    severity: Literal["all", "info", "low", "medium", "warning", "high", "critical"] = Query(
        default="all"
    ),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    """Return user-scoped notifications with unread count and optional filters."""
    items, total, unread_count = list_notifications(
        db,
        user_id=current_user.id,
        unread_only=unread_only,
        severity=severity,
        limit=limit,
        offset=offset,
    )
    return NotificationListResponse(
        items=[NotificationResponse.model_validate(item) for item in items],
        total=total,
        unread_count=unread_count,
    )


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    summary="Mark a single notification as read",
)
def read_single_notification(
    notification_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    """Mark a notification owned by current_user as read."""
    notif = mark_notification_read(
        db,
        user_id=current_user.id,
        notification_id=notification_id,
    )
    return NotificationResponse.model_validate(notif)


@router.post(
    "/read-all",
    response_model=MarkAllReadResponse,
    summary="Mark all unread notifications as read",
)
def read_all_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MarkAllReadResponse:
    """Mark all unread notifications for the authenticated user as read."""
    updated = mark_all_notifications_read(db, user_id=current_user.id)
    return MarkAllReadResponse(updated_count=updated, unread_count=0)
