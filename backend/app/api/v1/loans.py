"""Loan App Security Analysis and Document Upload API endpoints."""

import json
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.agents.orchestrator import CentralOrchestratorAgent
from app.api.deps import get_current_user
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.analysis import Analysis
from app.models.loan import LoanApp
from app.models.user import User
from app.schemas.fraud import AnalysisSummaryItem
from app.schemas.loan import LoanAnalysisResponse, LoanAnalyzeRequest
from app.services.document_parser import parse_uploaded_document

router = APIRouter(prefix="/loans", tags=["Loan App Security"])


def _load_loan_analysis(db: Session, analysis_id: UUID) -> Analysis | None:
    return db.scalar(
        select(Analysis)
        .options(
            selectinload(Analysis.agent_runs),
            selectinload(Analysis.risk_report),
            selectinload(Analysis.loan_app).selectinload(LoanApp.documents),
        )
        .where(Analysis.id == analysis_id)
    )


@router.post(
    "/analyze",
    response_model=LoanAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Run multi-agent security analysis on a loan application",
)
async def analyze_loan_app(
    payload: LoanAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LoanAnalysisResponse:
    """Coordinate Lender, Permission, Financial Terms, Privacy, and Loan Risk agents."""
    orchestrator = CentralOrchestratorAgent()
    analysis = await orchestrator.analyze_loan_app(
        db=db,
        user_id=current_user.id,
        payload=payload,
    )
    loaded = _load_loan_analysis(db, analysis.id)
    return LoanAnalysisResponse.model_validate(loaded)


@router.post(
    "/analyze-document",
    response_model=LoanAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Analyze a loan application with an uploaded PDF or TXT document (max 5 MB)",
)
async def analyze_loan_with_document(
    app_name: str = Form(..., min_length=2, max_length=160),
    claimed_lender: str | None = Form(default=None, max_length=200),
    registration_id: str | None = Form(default=None, max_length=100),
    website_url: str | None = Form(default=None, max_length=500),
    permissions_json: str = Form(default="[]"),
    stated_interest_rate: float | None = Form(default=None),
    processing_fee_pct: float | None = Form(default=None),
    tenure_days: int | None = Form(default=None),
    principal_amount: float | None = Form(default=None),
    privacy_policy_text: str | None = Form(default=None),
    terms_text: str | None = Form(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LoanAnalysisResponse:
    """Validate uploaded PDF/TXT document safely and run the full Loan App Security pipeline."""
    try:
        perms = json.loads(permissions_json or "[]")
        if not isinstance(perms, list):
            raise ValueError("permissions_json must be a JSON array.")
    except Exception as exc:
        raise AppError("Invalid permissions_json format.", status_code=422, code="validation_error") from exc

    raw_bytes = await file.read()
    parsed_doc = parse_uploaded_document(
        filename=file.filename,
        content_type=file.content_type,
        raw_bytes=raw_bytes,
    )

    payload = LoanAnalyzeRequest(
        app_name=app_name,
        claimed_lender=claimed_lender or None,
        registration_id=registration_id or None,
        website_url=website_url or None,
        permissions=[str(p) for p in perms],
        stated_interest_rate=stated_interest_rate,
        processing_fee_pct=processing_fee_pct,
        tenure_days=tenure_days,
        principal_amount=principal_amount,
        privacy_policy_text=privacy_policy_text or None,
        terms_text=terms_text or None,
    )

    orchestrator = CentralOrchestratorAgent()
    analysis = await orchestrator.analyze_loan_app(
        db=db,
        user_id=current_user.id,
        payload=payload,
        parsed_document=parsed_doc,
    )
    loaded = _load_loan_analysis(db, analysis.id)
    return LoanAnalysisResponse.model_validate(loaded)


@router.get(
    "/history",
    response_model=list[AnalysisSummaryItem],
    summary="List loan app security analyses for the authenticated user",
)
def list_loan_history(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AnalysisSummaryItem]:
    rows = db.scalars(
        select(Analysis)
        .where(
            Analysis.user_id == current_user.id,
            Analysis.module == "loan_security",
        )
        .order_by(Analysis.created_at.desc())
        .limit(limit)
    ).all()
    return [AnalysisSummaryItem.model_validate(r) for r in rows]


@router.get(
    "/analyses/{analysis_id}",
    response_model=LoanAnalysisResponse,
    summary="Retrieve full details for a single loan security analysis",
)
def get_loan_analysis(
    analysis_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LoanAnalysisResponse:
    analysis = _load_loan_analysis(db, analysis_id)
    if analysis is None or (analysis.user_id != current_user.id and current_user.role != "admin"):
        raise AppError("Loan analysis not found.", status_code=status.HTTP_404_NOT_FOUND, code="not_found")
    return LoanAnalysisResponse.model_validate(analysis)
