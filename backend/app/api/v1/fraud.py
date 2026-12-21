"""Financial Fraud Detection API endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.agents.orchestrator import CentralOrchestratorAgent
from app.api.deps import get_current_user
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.analysis import Analysis
from app.models.user import User
from app.schemas.fraud import (
    AnalysisSummaryItem,
    FraudAnalysisResponse,
    FraudAnalyzeRequest,
)

router = APIRouter(prefix="/fraud", tags=["Financial Fraud Detection"])


@router.post(
    "/analyze",
    response_model=FraudAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Run multi-agent financial fraud analysis on a transaction",
)
async def analyze_financial_fraud(
    payload: FraudAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FraudAnalysisResponse:
    """Coordinate Transaction, Account Intelligence, Network, and Risk Assessment agents."""
    orchestrator = CentralOrchestratorAgent()
    analysis = await orchestrator.analyze_transaction(
        db=db,
        user_id=current_user.id,
        payload=payload,
    )

    loaded = db.scalar(
        select(Analysis)
        .options(selectinload(Analysis.agent_runs), selectinload(Analysis.risk_report))
        .where(Analysis.id == analysis.id)
    )
    return FraudAnalysisResponse.model_validate(loaded)


@router.get(
    "/history",
    response_model=list[AnalysisSummaryItem],
    summary="List recent financial fraud analyses for the authenticated user",
)
def list_fraud_history(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AnalysisSummaryItem]:
    """Return user's past financial fraud analyses ordered newest-first."""
    rows = db.scalars(
        select(Analysis)
        .where(
            Analysis.user_id == current_user.id,
            Analysis.module == "financial_fraud",
        )
        .order_by(Analysis.created_at.desc())
        .limit(limit)
    ).all()
    return [AnalysisSummaryItem.model_validate(r) for r in rows]


@router.get(
    "/analyses/{analysis_id}",
    response_model=FraudAnalysisResponse,
    summary="Retrieve full details and agent execution trace for an analysis",
)
def get_fraud_analysis(
    analysis_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FraudAnalysisResponse:
    """Fetch a single analysis owned by the current user (or admin)."""
    analysis = db.scalar(
        select(Analysis)
        .options(selectinload(Analysis.agent_runs), selectinload(Analysis.risk_report))
        .where(Analysis.id == analysis_id)
    )
    if analysis is None or (analysis.user_id != current_user.id and current_user.role != "admin"):
        raise AppError("Analysis not found.", status_code=status.HTTP_404_NOT_FOUND, code="not_found")
    return FraudAnalysisResponse.model_validate(analysis)
