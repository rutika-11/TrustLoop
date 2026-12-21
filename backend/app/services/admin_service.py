"""Admin moderation, entity review, lender registry, and audit log services."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError, ConflictError
from app.models.analysis import Analysis
from app.models.fraud import FinancialEntity
from app.models.intelligence import CommunityReport
from app.models.loan import LenderRegistryEntry, LoanApp
from app.models.system import AuditLog
from app.models.user import User
from app.schemas.admin import (
    AdminAnalysisItem,
    AdminEntityItem,
    AdminEvidenceItem,
    AdminOverviewResponse,
    AdminReportItem,
    AuditLogResponse,
    LenderCreateRequest,
    LenderDeleteResponse,
    LenderUpdateRequest,
    ModerateReportRequest,
    UpdateEntityStatusRequest,
)
from app.services.intelligence_service import mask_identifier
from app.services.notification_service import notify_moderation_update

ALLOWED_REPORT_TRANSITIONS: dict[str, set[str]] = {
    "unverified": {"under_review", "corroborated", "dismissed"},
    "under_review": {"corroborated", "dismissed"},
    "corroborated": set(),
    "dismissed": set(),
}


def _sanitize_audit_details(details: dict | None) -> dict:
    """Mask sensitive fields (such as email) before returning audit details."""
    if not isinstance(details, dict):
        return {}
    sanitized = dict(details)
    if "email" in sanitized and isinstance(sanitized["email"], str):
        email = sanitized["email"]
        if "@" in email:
            local, domain = email.split("@", 1)
            sanitized["email"] = f"{mask_identifier(local, 'other')}@{domain}"
    return sanitized


def get_admin_overview(db: Session) -> AdminOverviewResponse:
    """Compute real database-backed platform statistics."""
    total_users = int(db.scalar(select(func.count(User.id))) or 0)
    total_analyses = int(db.scalar(select(func.count(Analysis.id))) or 0)
    fraud_count = int(
        db.scalar(select(func.count(Analysis.id)).where(Analysis.module == "financial_fraud")) or 0
    )
    loan_count = int(
        db.scalar(select(func.count(Analysis.id)).where(Analysis.module == "loan_security")) or 0
    )

    risk_rows = db.execute(
        select(Analysis.risk_level, func.count(Analysis.id)).group_by(Analysis.risk_level)
    ).all()
    risk_distribution = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    for level, cnt in risk_rows:
        if level in risk_distribution:
            risk_distribution[level] = int(cnt)

    pending_reports = int(
        db.scalar(
            select(func.count(CommunityReport.id)).where(
                CommunityReport.moderation_status.in_(["unverified", "under_review"])
            )
        )
        or 0
    )
    flagged_entities = int(
        db.scalar(
            select(func.count(FinancialEntity.id)).where(FinancialEntity.risk_flag_count > 0)
        )
        or 0
    )
    lender_count = int(
        db.scalar(
            select(func.count(LenderRegistryEntry.id)).where(
                LenderRegistryEntry.source_type != "archived"
            )
        )
        or 0
    )

    recent_mod_rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.action.like("admin.%"))
        .order_by(AuditLog.created_at.desc())
        .limit(10)
    ).all()

    recent_activity = [
        AuditLogResponse(
            id=row.id,
            actor_id=row.actor_id,
            action=row.action,
            resource_type=row.resource_type,
            resource_id=row.resource_id,
            details=_sanitize_audit_details(row.details),
            created_at=row.created_at,
        )
        for row in recent_mod_rows
    ]

    return AdminOverviewResponse(
        total_users=total_users,
        total_analyses=total_analyses,
        financial_fraud_analyses=fraud_count,
        loan_security_analyses=loan_count,
        risk_distribution=risk_distribution,
        pending_community_reports=pending_reports,
        flagged_financial_entities=flagged_entities,
        lender_registry_count=lender_count,
        recent_moderation_activity=recent_activity,
    )


def list_admin_reports(
    db: Session,
    *,
    moderation_status: str = "all",
    limit: int = 30,
    offset: int = 0,
) -> list[AdminReportItem]:
    """List community reports with masked entity context and evidence."""
    stmt = (
        select(CommunityReport)
        .options(selectinload(CommunityReport.evidence_items))
        .order_by(CommunityReport.created_at.desc())
    )
    if moderation_status != "all":
        stmt = stmt.where(CommunityReport.moderation_status == moderation_status)

    reports = db.scalars(stmt.offset(offset).limit(limit)).all()
    entity_ids = {r.entity_id for r in reports if r.entity_id is not None}
    entities_map: dict[UUID, FinancialEntity] = {}
    if entity_ids:
        for ent in db.scalars(select(FinancialEntity).where(FinancialEntity.id.in_(entity_ids))).all():
            entities_map[ent.id] = ent

    items: list[AdminReportItem] = []
    for rep in reports:
        ent = entities_map.get(rep.entity_id) if rep.entity_id else None
        items.append(
            AdminReportItem(
                id=rep.id,
                entity_id=rep.entity_id,
                entity_masked=ent.display_masked if ent else None,
                entity_verification_status=ent.verification_status if ent else None,
                loan_app_name=rep.loan_app_name,
                category=rep.category,
                description=rep.description,
                moderation_status=rep.moderation_status,
                reviewed_by=rep.reviewed_by,
                reviewed_at=rep.reviewed_at,
                created_at=rep.created_at,
                evidence_items=[
                    AdminEvidenceItem(
                        evidence_type=ev.evidence_type,
                        summary=ev.summary,
                        source_label=ev.source_label,
                    )
                    for ev in rep.evidence_items
                ],
            )
        )
    return items


def moderate_community_report(
    db: Session,
    *,
    admin_user: User,
    report_id: UUID,
    payload: ModerateReportRequest,
) -> AdminReportItem:
    """Apply a validated moderation transition while keeping entity status distinct."""
    report = db.scalar(
        select(CommunityReport)
        .options(selectinload(CommunityReport.evidence_items))
        .where(CommunityReport.id == report_id)
    )
    if report is None:
        raise AppError("Community report not found.", status_code=status.HTTP_404_NOT_FOUND, code="not_found")

    current_status = report.moderation_status
    next_status = payload.moderation_status
    allowed_next = ALLOWED_REPORT_TRANSITIONS.get(current_status, set())

    if next_status not in allowed_next:
        raise ConflictError(
            f"Invalid moderation transition from '{current_status}' to '{next_status}'."
        )

    report.moderation_status = next_status
    report.reviewed_by = admin_user.id
    report.reviewed_at = datetime.now(timezone.utc)

    entity = db.get(FinancialEntity, report.entity_id) if report.entity_id else None
    target_label = entity.display_masked if entity else (report.loan_app_name or "reported item")

    # Notify original reporter (respecting preferences & idempotency key)
    notify_moderation_update(
        db,
        user_id=report.reporter_id,
        report_id=report.id,
        moderation_status=next_status,
        target_label=target_label,
    )

    db.add(
        AuditLog(
            actor_id=admin_user.id,
            action="admin.report.moderated",
            resource_type="community_report",
            resource_id=str(report.id),
            details={
                "previous_status": current_status,
                "new_status": next_status,
                "review_note": payload.review_note,
            },
        )
    )
    db.commit()
    db.refresh(report)

    return AdminReportItem(
        id=report.id,
        entity_id=report.entity_id,
        entity_masked=entity.display_masked if entity else None,
        entity_verification_status=entity.verification_status if entity else None,
        loan_app_name=report.loan_app_name,
        category=report.category,
        description=report.description,
        moderation_status=report.moderation_status,
        reviewed_by=report.reviewed_by,
        reviewed_at=report.reviewed_at,
        created_at=report.created_at,
        evidence_items=[
            AdminEvidenceItem(
                evidence_type=ev.evidence_type,
                summary=ev.summary,
                source_label=ev.source_label,
            )
            for ev in report.evidence_items
        ],
    )


def list_admin_entities(
    db: Session,
    *,
    verification_status: str = "all",
    flagged_only: bool = False,
    limit: int = 30,
    offset: int = 0,
) -> list[AdminEntityItem]:
    """List masked financial entities for admin review."""
    stmt = select(FinancialEntity).order_by(
        FinancialEntity.risk_flag_count.desc(), FinancialEntity.last_seen_at.desc()
    )
    if verification_status != "all":
        stmt = stmt.where(FinancialEntity.verification_status == verification_status)
    if flagged_only:
        stmt = stmt.where(FinancialEntity.risk_flag_count > 0)

    entities = db.scalars(stmt.offset(offset).limit(limit)).all()
    entity_ids = [e.id for e in entities]
    report_counts: dict[UUID, dict[str, int]] = {eid: {"unverified": 0, "corroborated": 0} for eid in entity_ids}
    if entity_ids:
        rows = db.execute(
            select(
                CommunityReport.entity_id,
                CommunityReport.moderation_status,
                func.count(CommunityReport.id),
            )
            .where(CommunityReport.entity_id.in_(entity_ids))
            .group_by(CommunityReport.entity_id, CommunityReport.moderation_status)
        ).all()
        for eid, st, cnt in rows:
            if eid in report_counts:
                if st in ("unverified", "under_review"):
                    report_counts[eid]["unverified"] += int(cnt)
                elif st == "corroborated":
                    report_counts[eid]["corroborated"] += int(cnt)

    return [
        AdminEntityItem(
            id=ent.id,
            entity_type=ent.entity_type,
            display_masked=ent.display_masked,
            verification_status=ent.verification_status,
            risk_flag_count=ent.risk_flag_count,
            unverified_report_count=report_counts[ent.id]["unverified"],
            corroborated_report_count=report_counts[ent.id]["corroborated"],
            first_seen_at=ent.first_seen_at,
            last_seen_at=ent.last_seen_at,
        )
        for ent in entities
    ]


def update_entity_status(
    db: Session,
    *,
    admin_user: User,
    entity_id: UUID,
    payload: UpdateEntityStatusRequest,
) -> AdminEntityItem:
    """Update an entity's verification status with audit logging."""
    ent = db.get(FinancialEntity, entity_id)
    if ent is None:
        raise AppError("Financial entity not found.", status_code=status.HTTP_404_NOT_FOUND, code="not_found")

    prev_status = ent.verification_status
    ent.verification_status = payload.verification_status

    db.add(
        AuditLog(
            actor_id=admin_user.id,
            action="admin.entity.updated",
            resource_type="financial_entity",
            resource_id=str(ent.id),
            details={
                "previous_status": prev_status,
                "new_status": payload.verification_status,
                "review_note": payload.review_note,
            },
        )
    )
    db.commit()
    db.refresh(ent)

    items = list_admin_entities(db, verification_status="all", limit=1, offset=0)
    # Query exact counts for this entity
    unverified_cnt = int(
        db.scalar(
            select(func.count(CommunityReport.id)).where(
                CommunityReport.entity_id == ent.id,
                CommunityReport.moderation_status.in_(["unverified", "under_review"]),
            )
        )
        or 0
    )
    corroborated_cnt = int(
        db.scalar(
            select(func.count(CommunityReport.id)).where(
                CommunityReport.entity_id == ent.id,
                CommunityReport.moderation_status == "corroborated",
            )
        )
        or 0
    )
    return AdminEntityItem(
        id=ent.id,
        entity_type=ent.entity_type,
        display_masked=ent.display_masked,
        verification_status=ent.verification_status,
        risk_flag_count=ent.risk_flag_count,
        unverified_report_count=unverified_cnt,
        corroborated_report_count=corroborated_cnt,
        first_seen_at=ent.first_seen_at,
        last_seen_at=ent.last_seen_at,
    )


def list_lenders(
    db: Session,
    *,
    include_archived: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> list[LenderRegistryEntry]:
    stmt = select(LenderRegistryEntry).order_by(LenderRegistryEntry.legal_name.asc())
    if not include_archived:
        stmt = stmt.where(LenderRegistryEntry.source_type != "archived")
    return list(db.scalars(stmt.offset(offset).limit(limit)).all())


def create_lender(
    db: Session,
    *,
    admin_user: User,
    payload: LenderCreateRequest,
) -> LenderRegistryEntry:
    entry = LenderRegistryEntry(
        legal_name=payload.legal_name,
        registration_id=payload.registration_id,
        category=payload.category,
        official_domains=payload.official_domains,
        source_type=payload.source_type,
        source_note=payload.source_note,
        last_verified_at=datetime.now(timezone.utc)
        if payload.source_type == "external_verified"
        else None,
    )
    db.add(entry)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("A lender with this registration ID already exists.") from exc

    db.add(
        AuditLog(
            actor_id=admin_user.id,
            action="admin.lender.created",
            resource_type="lender_registry",
            resource_id=str(entry.id),
            details={"legal_name": entry.legal_name, "source_type": entry.source_type},
        )
    )
    db.commit()
    db.refresh(entry)
    return entry


def update_lender(
    db: Session,
    *,
    admin_user: User,
    lender_id: UUID,
    payload: LenderUpdateRequest,
) -> LenderRegistryEntry:
    entry = db.get(LenderRegistryEntry, lender_id)
    if entry is None:
        raise AppError("Lender registry entry not found.", status_code=status.HTTP_404_NOT_FOUND, code="not_found")

    if payload.legal_name is not None:
        entry.legal_name = payload.legal_name
    if payload.registration_id is not None:
        entry.registration_id = payload.registration_id
    if payload.category is not None:
        entry.category = payload.category
    if payload.official_domains is not None:
        entry.official_domains = payload.official_domains
    if payload.source_type is not None:
        entry.source_type = payload.source_type
        if payload.source_type == "external_verified":
            entry.last_verified_at = datetime.now(timezone.utc)
    if payload.source_note is not None:
        entry.source_note = payload.source_note

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("A lender with this registration ID already exists.") from exc

    db.add(
        AuditLog(
            actor_id=admin_user.id,
            action="admin.lender.updated",
            resource_type="lender_registry",
            resource_id=str(entry.id),
            details={"legal_name": entry.legal_name, "source_type": entry.source_type},
        )
    )
    db.commit()
    db.refresh(entry)
    return entry


def delete_lender(
    db: Session,
    *,
    admin_user: User,
    lender_id: UUID,
) -> LenderDeleteResponse:
    """Soft-archive if referenced by LoanApp records; otherwise delete cleanly."""
    entry = db.get(LenderRegistryEntry, lender_id)
    if entry is None:
        raise AppError("Lender registry entry not found.", status_code=status.HTTP_404_NOT_FOUND, code="not_found")

    ref_count = int(
        db.scalar(select(func.count(LoanApp.id)).where(LoanApp.matched_lender_id == entry.id)) or 0
    )
    if ref_count > 0:
        entry.source_type = "archived"
        entry.source_note = f"[ARCHIVED by admin] {entry.source_note}"
        db.add(
            AuditLog(
                actor_id=admin_user.id,
                action="admin.lender.archived",
                resource_type="lender_registry",
                resource_id=str(entry.id),
                details={"legal_name": entry.legal_name, "referenced_loan_apps": ref_count},
            )
        )
        db.commit()
        return LenderDeleteResponse(
            id=entry.id,
            action="archived",
            message=f"Lender entry archived because {ref_count} loan analysis record(s) reference it.",
        )

    legal_name = entry.legal_name
    db.delete(entry)
    db.add(
        AuditLog(
            actor_id=admin_user.id,
            action="admin.lender.deleted",
            resource_type="lender_registry",
            resource_id=str(lender_id),
            details={"legal_name": legal_name},
        )
    )
    db.commit()
    return LenderDeleteResponse(
        id=lender_id,
        action="deleted",
        message="Lender registry entry deleted.",
    )


def list_admin_analyses(
    db: Session,
    *,
    module: str = "all",
    risk_level: str = "all",
    limit: int = 30,
    offset: int = 0,
) -> list[AdminAnalysisItem]:
    """Return masked platform analyses for monitoring."""
    stmt = select(Analysis).order_by(Analysis.created_at.desc())
    if module != "all":
        stmt = stmt.where(Analysis.module == module)
    if risk_level != "all":
        stmt = stmt.where(Analysis.risk_level == risk_level)
    rows = db.scalars(stmt.offset(offset).limit(limit)).all()
    return [AdminAnalysisItem.model_validate(r) for r in rows]


def list_audit_logs(
    db: Session,
    *,
    action: str | None = None,
    resource_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[AuditLogResponse]:
    """List filterable audit logs with sensitive fields masked."""
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))
    if resource_type:
        stmt = stmt.where(AuditLog.resource_type == resource_type.strip())
    if date_from:
        stmt = stmt.where(AuditLog.created_at >= date_from)
    if date_to:
        stmt = stmt.where(AuditLog.created_at <= date_to)

    rows = db.scalars(stmt.offset(offset).limit(limit)).all()
    return [
        AuditLogResponse(
            id=row.id,
            actor_id=row.actor_id,
            action=row.action,
            resource_type=row.resource_type,
            resource_id=row.resource_id,
            details=_sanitize_audit_details(row.details),
            created_at=row.created_at,
        )
        for row in rows
    ]
