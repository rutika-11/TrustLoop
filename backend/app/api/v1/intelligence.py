"""Shared Fraud Intelligence endpoints (unverified community reports & masked lookup)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.fraud import FinancialEntity
from app.models.intelligence import CommunityReport, EvidenceItem
from app.models.system import AuditLog
from app.models.user import User
from app.schemas.fraud import (
    CommunityReportCreateRequest,
    CommunityReportResponse,
    FinancialEntitySummary,
)
from app.services.intelligence_service import upsert_financial_entity

router = APIRouter(prefix="/intelligence", tags=["Shared Fraud Intelligence"])


@router.post(
    "/reports",
    response_model=CommunityReportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit an unverified community report on a suspicious identifier",
)
def create_community_report(
    payload: CommunityReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CommunityReportResponse:
    """Store a user report strictly with moderation_status='unverified'."""
    entity = upsert_financial_entity(
        db,
        identifier=payload.identifier,
        entity_type=payload.entity_type,
    )

    report = CommunityReport(
        reporter_id=current_user.id,
        entity_id=entity.id,
        category=payload.category,
        description=payload.description,
        moderation_status="unverified",
    )
    db.add(report)
    db.flush()

    if payload.evidence_summary:
        db.add(
            EvidenceItem(
                report_id=report.id,
                evidence_type="user_statement",
                summary=payload.evidence_summary,
                source_label="community_unverified",
            )
        )

    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="intelligence.report.submitted",
            resource_type="community_report",
            resource_id=str(report.id),
            details={"entity_type": payload.entity_type, "moderation_status": "unverified"},
        )
    )
    db.commit()
    db.refresh(report)
    return CommunityReportResponse.model_validate(report)


@router.get(
    "/entities",
    response_model=list[FinancialEntitySummary],
    summary="List masked financial entities recorded in shared intelligence",
)
def list_tracked_entities(
    limit: int = Query(default=25, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FinancialEntitySummary]:
    """Return masked entities ordered by most recently seen."""
    entities = db.scalars(
        select(FinancialEntity)
        .order_by(FinancialEntity.last_seen_at.desc())
        .limit(limit)
    ).all()
    return [FinancialEntitySummary.model_validate(e) for e in entities]
