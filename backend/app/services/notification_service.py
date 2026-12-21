"""User-scoped in-app notification service with preference checks and deduplication."""

from uuid import UUID

from fastapi import status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.system import Notification
from app.models.user import User

ALLOWED_SEVERITIES = {"info", "low", "medium", "warning", "high", "critical"}

DEFAULT_NOTIFICATION_PREFERENCES: dict[str, bool] = {
    "notify_high_risk": True,
    "notify_analysis_complete": False,
    "notify_moderation_updates": True,
}


def resolve_notification_preferences(user: User | None) -> dict[str, bool]:
    """Return effective notification booleans with sensible defaults for existing users."""
    prefs = dict(DEFAULT_NOTIFICATION_PREFERENCES)
    if user is not None and isinstance(user.preferences, dict):
        for key in DEFAULT_NOTIFICATION_PREFERENCES:
            if key in user.preferences and isinstance(user.preferences[key], bool):
                prefs[key] = user.preferences[key]
    return prefs


def create_notification(
    db: Session,
    *,
    user_id: UUID,
    severity: str,
    title: str,
    body: str,
    link_path: str | None = None,
    event_type: str | None = None,
    idempotency_key: str | None = None,
    deduplicate: bool = True,
) -> Notification | None:
    """Create a user-specific notification with event-key idempotency and safe conflict handling."""
    clean_severity = severity.lower().strip()
    if clean_severity not in ALLOWED_SEVERITIES:
        raise ValueError(f"Unsupported notification severity '{severity}'.")

    clean_title = title.strip()[:160]
    clean_body = body.strip()
    clean_link = link_path.strip()[:200] if link_path else None
    clean_event = event_type.strip()[:48] if event_type else None
    clean_key = idempotency_key.strip()[:160] if idempotency_key else None

    if deduplicate and clean_key is not None:
        for pending in db.new:
            if (
                isinstance(pending, Notification)
                and pending.user_id == user_id
                and pending.idempotency_key == clean_key
            ):
                return None

        existing_id = db.scalar(
            select(Notification.id)
            .where(
                Notification.user_id == user_id,
                Notification.idempotency_key == clean_key,
            )
            .limit(1)
        )
        if existing_id is not None:
            return None

    notif = Notification(
        user_id=user_id,
        event_type=clean_event,
        idempotency_key=clean_key,
        severity=clean_severity,
        title=clean_title,
        body=clean_body,
        link_path=clean_link,
        is_read=False,
    )
    if clean_key is not None:
        try:
            with db.begin_nested():
                db.add(notif)
                db.flush()
        except IntegrityError:
            return None
    else:
        db.add(notif)
    return notif


def notify_analysis_outcome(
    db: Session,
    *,
    user_id: UUID,
    analysis_id: UUID,
    module: str,
    risk_level: str,
    overall_score: float,
    target_label: str,
) -> Notification | None:
    """Emit high-risk alert or optional completion notification based on user preferences."""
    user = db.get(User, user_id)
    prefs = resolve_notification_preferences(user)
    link_path = f"/reports/{analysis_id}"
    module_label = "Loan App" if module == "loan_security" else "Payment"

    if risk_level in ("high", "critical"):
        if not prefs["notify_high_risk"]:
            return None
        severity = "critical" if risk_level == "critical" else "high"
        title = f"{risk_level.capitalize()} Risk {module_label} Detected ({overall_score:.0f}/100)"
        body = (
            f"{module_label} analysis for {target_label} scored {overall_score:.1f}/100 "
            f"({risk_level.upper()})."
        )
        return create_notification(
            db,
            user_id=user_id,
            severity=severity,
            title=title,
            body=body,
            link_path=link_path,
            event_type="analysis_outcome",
            idempotency_key=f"analysis_outcome:{analysis_id}",
            deduplicate=True,
        )

    if prefs["notify_analysis_complete"]:
        title = f"{module_label} Analysis Completed ({overall_score:.0f}/100)"
        body = (
            f"{module_label} analysis for {target_label} completed with "
            f"{risk_level.upper()} risk ({overall_score:.1f}/100)."
        )
        return create_notification(
            db,
            user_id=user_id,
            severity="info",
            title=title,
            body=body,
            link_path=link_path,
            event_type="analysis_outcome",
            idempotency_key=f"analysis_outcome:{analysis_id}",
            deduplicate=True,
        )

    return None


def notify_moderation_update(
    db: Session,
    *,
    user_id: UUID,
    report_id: UUID,
    moderation_status: str,
    target_label: str,
) -> Notification | None:
    """Reusable interface for Phase 4B admin moderation notifications."""
    user = db.get(User, user_id)
    prefs = resolve_notification_preferences(user)
    if not prefs["notify_moderation_updates"]:
        return None

    severity = "high" if moderation_status == "corroborated" else "info"
    title = f"Community Report {moderation_status.replace('_', ' ').title()}"
    body = f"Your report ({str(report_id)[:8]}) regarding {target_label} is now '{moderation_status}'."
    return create_notification(
        db,
        user_id=user_id,
        severity=severity,
        title=title,
        body=body,
        link_path=f"/fraud-network?report={report_id}",
        event_type="moderation_update",
        idempotency_key=f"moderation_update:{report_id}:{moderation_status}",
        deduplicate=True,
    )


def get_unread_count(db: Session, *, user_id: UUID) -> int:
    """Return unread notification count for a specific user."""
    return int(
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )


def list_notifications(
    db: Session,
    *,
    user_id: UUID,
    unread_only: bool = False,
    severity: str | None = None,
    limit: int = 30,
    offset: int = 0,
) -> tuple[list[Notification], int, int]:
    """List notifications strictly for user_id with optional unread/severity filters."""
    base_filter = [Notification.user_id == user_id]
    if unread_only:
        base_filter.append(Notification.is_read.is_(False))
    if severity and severity != "all":
        base_filter.append(Notification.severity == severity)

    total = int(db.scalar(select(func.count(Notification.id)).where(*base_filter)) or 0)
    items = list(
        db.scalars(
            select(Notification)
            .where(*base_filter)
            .order_by(Notification.created_at.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    unread_count = get_unread_count(db, user_id=user_id)
    return items, total, unread_count


def mark_notification_read(
    db: Session,
    *,
    user_id: UUID,
    notification_id: UUID,
) -> Notification:
    """Mark a single notification as read, enforcing strict ownership."""
    notif = db.get(Notification, notification_id)
    if notif is None or notif.user_id != user_id:
        raise AppError(
            "Notification not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="not_found",
        )
    if not notif.is_read:
        notif.is_read = True
        db.commit()
        db.refresh(notif)
    return notif


def mark_all_notifications_read(db: Session, *, user_id: UUID) -> int:
    """Mark all unread notifications for user_id as read and return updated row count."""
    result = db.execute(
        update(Notification)
        .where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True)
    )
    db.commit()
    return int(result.rowcount or 0)
