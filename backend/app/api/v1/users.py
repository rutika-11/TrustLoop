"""Authenticated user profile endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.analysis import Analysis
from app.models.system import Notification
from app.models.user import User
from app.schemas.fraud import AnalysisSummaryItem
from app.schemas.user import UpdateProfileRequest, UserResponse

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse, summary="Get current user profile")
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the authenticated user's profile."""
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse, summary="Update current user profile")
def update_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update full name or non-sensitive preferences for the authenticated user."""
    if payload.full_name is not None:
        current_user.full_name = payload.full_name
    if payload.preferences is not None:
        merged = dict(current_user.preferences or {})
        merged.update(payload.preferences)
        current_user.preferences = merged
    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.get("/me/dashboard", summary="Get real analysis summary counts for the user dashboard")
def get_user_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return real database counts and recent analyses for the authenticated user."""
    total_analyses = int(
        db.scalar(select(func.count(Analysis.id)).where(Analysis.user_id == current_user.id)) or 0
    )
    high_risk_count = int(
        db.scalar(
            select(func.count(Analysis.id)).where(
                Analysis.user_id == current_user.id,
                Analysis.risk_level.in_(["high", "critical"]),
            )
        )
        or 0
    )
    unread_notifications = int(
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == current_user.id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )
    recent = db.scalars(
        select(Analysis)
        .where(Analysis.user_id == current_user.id)
        .order_by(Analysis.created_at.desc())
        .limit(5)
    ).all()

    return {
        "total_analyses": total_analyses,
        "high_risk_count": high_risk_count,
        "unread_notifications": unread_notifications,
        "recent_analyses": [AnalysisSummaryItem.model_validate(r).model_dump() for r in recent],
    }
