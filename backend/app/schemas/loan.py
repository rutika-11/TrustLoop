"""Pydantic v2 schemas for Loan App Security Analysis, History, and Reports."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.fraud import AgentRunResponse, RiskReportResponse


class LoanAnalyzeRequest(BaseModel):
    """Loan application security analysis request (supports partial information)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    app_name: str = Field(min_length=2, max_length=160)
    package_name: str | None = Field(default=None, max_length=200)
    website_url: str | None = Field(default=None, max_length=500)
    claimed_lender: str | None = Field(default=None, max_length=200)
    registration_id: str | None = Field(default=None, max_length=100)
    permissions: list[str] = Field(default_factory=list, max_length=60)
    stated_interest_rate: float | None = Field(default=None, ge=0, le=5000)
    processing_fee_pct: float | None = Field(default=None, ge=0, le=100)
    tenure_days: int | None = Field(default=None, ge=1, le=3650)
    principal_amount: float | None = Field(default=None, gt=0, le=100_000_000)
    privacy_policy_text: str | None = Field(default=None, max_length=20_000)
    terms_text: str | None = Field(default=None, max_length=20_000)

    @field_validator("website_url")
    @classmethod
    def validate_url_scheme(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        trimmed = value.strip()
        if not (trimmed.lower().startswith("http://") or trimmed.lower().startswith("https://")):
            raise ValueError("Website URL must start with http:// or https://.")
        return trimmed


class LoanDocumentResponse(BaseModel):
    """Safe metadata for an uploaded loan document."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    file_type: str
    size_bytes: int
    sha256_hash: str
    parse_status: str
    created_at: datetime


class LoanAppDetailResponse(BaseModel):
    """Loan app record attached to an analysis."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    app_name: str
    package_name: str | None
    website_url: str | None
    claimed_lender: str | None
    permissions: list[str]
    stated_interest_rate: float | None
    processing_fee_pct: float | None
    tenure_days: int | None
    principal_amount: float | None
    documents: list[LoanDocumentResponse] = []


class LoanAnalysisResponse(BaseModel):
    """Full response for a completed Loan App Security analysis."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    module: str
    status: str
    input_summary: dict
    demo_mode: bool
    ai_mode: str
    overall_score: float | None
    risk_level: str | None
    confidence: float | None
    created_at: datetime
    completed_at: datetime | None
    loan_app: LoanAppDetailResponse | None = None
    risk_report: RiskReportResponse | None = None
    agent_runs: list[AgentRunResponse] = []


class ReportListItem(BaseModel):
    """Summary entry for unified reports & history views."""

    analysis_id: UUID
    report_id: UUID
    module: str
    title: str
    overall_score: float | None
    risk_level: str | None
    confidence: float | None
    verification_status: str
    ai_mode: str
    created_at: datetime
