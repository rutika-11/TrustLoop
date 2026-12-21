"""Risk Reports listing, detail retrieval, and PDF/JSON export endpoints."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.analysis import Analysis, RiskReport
from app.models.loan import LoanApp
from app.models.user import User
from app.schemas.loan import ReportListItem
from app.services.pdf_export import render_analysis_pdf

router = APIRouter(prefix="/reports", tags=["Risk Reports"])


@router.get(
    "",
    response_model=list[ReportListItem],
    summary="List generated risk reports for the authenticated user",
)
def list_reports(
    module: Literal["all", "financial_fraud", "loan_security"] = Query(default="all"),
    risk_level: Literal["all", "low", "medium", "high", "critical"] = Query(default="all"),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReportListItem]:
    stmt = (
        select(Analysis)
        .join(RiskReport, RiskReport.analysis_id == Analysis.id)
        .options(selectinload(Analysis.risk_report))
        .where(Analysis.user_id == current_user.id)
    )
    if module != "all":
        stmt = stmt.where(Analysis.module == module)
    if risk_level != "all":
        stmt = stmt.where(Analysis.risk_level == risk_level)

    rows = db.scalars(stmt.order_by(Analysis.created_at.desc()).limit(limit)).all()
    items: list[ReportListItem] = []
    for a in rows:
        if not a.risk_report:
            continue
        prov = a.risk_report.provenance_summary or {}
        items.append(
            ReportListItem(
                analysis_id=a.id,
                report_id=a.risk_report.id,
                module=a.module,
                title=a.risk_report.title,
                overall_score=a.overall_score,
                risk_level=a.risk_level,
                confidence=a.confidence,
                verification_status=str(prov.get("verification_status", "unverified")),
                ai_mode=a.ai_mode,
                created_at=a.created_at,
            )
        )
    return items


@router.get(
    "/{analysis_id}",
    summary="Retrieve a complete risk report and agent trace by analysis ID",
)
def get_report_detail(
    analysis_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    from app.api.v1.analyses import get_unified_analysis_detail

    return get_unified_analysis_detail(analysis_id=analysis_id, current_user=current_user, db=db)


@router.get(
    "/{analysis_id}/export",
    summary="Export a user-owned risk report as PDF or JSON",
)
def export_report(
    analysis_id: UUID,
    format: Literal["pdf", "json"] = Query(default="pdf"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    analysis = db.scalar(
        select(Analysis)
        .options(
            selectinload(Analysis.agent_runs),
            selectinload(Analysis.risk_report),
            selectinload(Analysis.loan_app).selectinload(LoanApp.documents),
        )
        .where(Analysis.id == analysis_id)
    )
    if analysis is None or (analysis.user_id != current_user.id and current_user.role != "admin"):
        raise AppError("Report not found.", status_code=status.HTTP_404_NOT_FOUND, code="not_found")

    if format == "json":
        from app.api.v1.analyses import get_unified_analysis_detail
        import json

        payload = get_unified_analysis_detail(
            analysis_id=analysis_id, current_user=current_user, db=db
        )
        return Response(
            content=json.dumps(payload, default=str, indent=2),
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="trustloop-report-{analysis_id}.json"'
            },
        )

    pdf_bytes = render_analysis_pdf(analysis)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="trustloop-report-{analysis_id}.pdf"'
        },
    )
