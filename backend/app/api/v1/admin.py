"""Admin Moderation, Entity Management, Lender Registry, and Audit API endpoints.

Every route in this router is strictly protected by Depends(require_admin).
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.admin import (
    AdminAnalysisItem,
    AdminEntityItem,
    AdminOverviewResponse,
    AdminReportItem,
    AuditLogResponse,
    LenderCreateRequest,
    LenderDeleteResponse,
    LenderRegistryResponse,
    LenderUpdateRequest,
    ModerateReportRequest,
    UpdateEntityStatusRequest,
)
from app.services.admin_service import (
    create_lender,
    delete_lender,
    get_admin_overview,
    list_admin_analyses,
    list_admin_entities,
    list_admin_reports,
    list_audit_logs,
    list_lenders,
    moderate_community_report,
    update_entity_status,
    update_lender,
)

router = APIRouter(
    prefix="/admin",
    tags=["Admin Moderation"],
    dependencies=[Depends(require_admin)],
)


@router.get("/overview", response_model=AdminOverviewResponse, summary="Admin platform overview")
def admin_overview(db: Session = Depends(get_db)) -> AdminOverviewResponse:
    return get_admin_overview(db)


@router.get("/reports", response_model=list[AdminReportItem], summary="List community reports")
def admin_list_reports(
    moderation_status: Literal["all", "unverified", "under_review", "corroborated", "dismissed"] = Query(
        default="all"
    ),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[AdminReportItem]:
    return list_admin_reports(
        db,
        moderation_status=moderation_status,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/reports/{report_id}/moderate",
    response_model=AdminReportItem,
    summary="Moderate a community report",
)
def admin_moderate_report(
    report_id: UUID,
    payload: ModerateReportRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminReportItem:
    return moderate_community_report(
        db,
        admin_user=admin_user,
        report_id=report_id,
        payload=payload,
    )


@router.get("/entities", response_model=list[AdminEntityItem], summary="List financial entities")
def admin_list_entities(
    verification_status: Literal["all", "unverified", "under_review", "corroborated", "dismissed"] = Query(
        default="all"
    ),
    flagged_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[AdminEntityItem]:
    return list_admin_entities(
        db,
        verification_status=verification_status,
        flagged_only=flagged_only,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/entities/{entity_id}",
    response_model=AdminEntityItem,
    summary="Update financial entity verification status",
)
def admin_update_entity(
    entity_id: UUID,
    payload: UpdateEntityStatusRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminEntityItem:
    return update_entity_status(
        db,
        admin_user=admin_user,
        entity_id=entity_id,
        payload=payload,
    )


@router.get("/lenders", response_model=list[LenderRegistryResponse], summary="List lender registry")
def admin_list_lenders(
    include_archived: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[LenderRegistryResponse]:
    rows = list_lenders(db, include_archived=include_archived, limit=limit, offset=offset)
    return [LenderRegistryResponse.model_validate(r) for r in rows]


@router.post(
    "/lenders",
    response_model=LenderRegistryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a lender registry entry",
)
def admin_create_lender(
    payload: LenderCreateRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> LenderRegistryResponse:
    entry = create_lender(db, admin_user=admin_user, payload=payload)
    return LenderRegistryResponse.model_validate(entry)


@router.patch(
    "/lenders/{lender_id}",
    response_model=LenderRegistryResponse,
    summary="Update a lender registry entry",
)
def admin_update_lender(
    lender_id: UUID,
    payload: LenderUpdateRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> LenderRegistryResponse:
    entry = update_lender(db, admin_user=admin_user, lender_id=lender_id, payload=payload)
    return LenderRegistryResponse.model_validate(entry)


@router.delete(
    "/lenders/{lender_id}",
    response_model=LenderDeleteResponse,
    summary="Delete or archive a lender registry entry",
)
def admin_delete_lender(
    lender_id: UUID,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> LenderDeleteResponse:
    return delete_lender(db, admin_user=admin_user, lender_id=lender_id)


@router.get("/analyses", response_model=list[AdminAnalysisItem], summary="Monitor recent analyses")
def admin_list_analyses(
    module: Literal["all", "financial_fraud", "loan_security"] = Query(default="all"),
    risk_level: Literal["all", "low", "medium", "high", "critical"] = Query(default="all"),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[AdminAnalysisItem]:
    return list_admin_analyses(
        db,
        module=module,
        risk_level=risk_level,
        limit=limit,
        offset=offset,
    )


@router.get("/audit-logs", response_model=list[AuditLogResponse], summary="View audit logs")
def admin_list_audit_logs(
    action: str | None = Query(default=None, max_length=80),
    resource_type: str | None = Query(default=None, max_length=64),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[AuditLogResponse]:
    return list_audit_logs(
        db,
        action=action,
        resource_type=resource_type,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )
