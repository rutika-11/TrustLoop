"""Unified Analysis History endpoints across Financial Fraud and Loan Security."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.analysis import Analysis
from app.models.loan import LoanApp
from app.models.user import User
from app.schemas.fraud import AnalysisSummaryItem

router = APIRouter(prefix="/analyses", tags=["Unified Analysis History"])


@router.get(
    "",
    response_model=list[AnalysisSummaryItem],
    summary="List unified analysis history across all modules",
)
def list_unified_analyses(
    module: Literal["all", "financial_fraud", "loan_security"] = Query(default="all"),
    risk_level: Literal["all", "low", "medium", "high", "critical"] = Query(default="all"),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AnalysisSummaryItem]:
    """Return user's analyses filtered optionally by module and risk category."""
    stmt = select(Analysis).where(Analysis.user_id == current_user.id)
    if module != "all":
        stmt = stmt.where(Analysis.module == module)
    if risk_level != "all":
        stmt = stmt.where(Analysis.risk_level == risk_level)

    rows = db.scalars(stmt.order_by(Analysis.created_at.desc()).limit(limit)).all()
    return [AnalysisSummaryItem.model_validate(r) for r in rows]


@router.get(
    "/{analysis_id}",
    summary="Retrieve full details for any user-owned analysis",
)
def get_unified_analysis_detail(
    analysis_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return unified analysis + risk report + agent runs (+ loan_app if applicable)."""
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
        raise AppError("Analysis not found.", status_code=status.HTTP_404_NOT_FOUND, code="not_found")

    from app.schemas.fraud import AgentRunResponse, RiskReportResponse
    from app.schemas.loan import LoanAppDetailResponse

    return {
        "id": str(analysis.id),
        "module": analysis.module,
        "status": analysis.status,
        "input_summary": analysis.input_summary,
        "demo_mode": analysis.demo_mode,
        "ai_mode": analysis.ai_mode,
        "overall_score": analysis.overall_score,
        "risk_level": analysis.risk_level,
        "confidence": analysis.confidence,
        "created_at": analysis.created_at,
        "completed_at": analysis.completed_at,
        "loan_app": (
            LoanAppDetailResponse.model_validate(analysis.loan_app).model_dump()
            if analysis.loan_app
            else None
        ),
        "risk_report": (
            RiskReportResponse.model_validate(analysis.risk_report).model_dump()
            if analysis.risk_report
            else None
        ),
        "agent_runs": [
            AgentRunResponse.model_validate(r).model_dump() for r in analysis.agent_runs
        ],
    }
