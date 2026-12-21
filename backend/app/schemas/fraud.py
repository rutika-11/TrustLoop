"""Pydantic v2 schemas for Financial Fraud Detection, Network Graph, and Shared Intelligence."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FraudAnalyzeRequest(BaseModel):
    """Validated user input for a financial fraud transaction analysis."""

    model_config = ConfigDict(str_strip_whitespace=True)

    amount: float = Field(gt=0, le=100_000_000)
    currency: Literal["INR", "USD", "EUR", "GBP"] = "INR"
    channel: Literal["upi", "imps", "neft", "rtgs", "card", "bank_transfer"] = "upi"
    transaction_time: datetime
    frequency_24h: int = Field(default=1, ge=1, le=200)
    sender_identifier: str = Field(min_length=3, max_length=160)
    sender_type: Literal["upi_id", "bank_account", "phone", "user_account"] = "upi_id"
    receiver_identifier: str = Field(min_length=3, max_length=160)
    receiver_type: Literal["upi_id", "bank_account", "phone", "merchant"] = "upi_id"
    ifsc_code: str | None = Field(default=None, max_length=16)
    receiver_name: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    supporting_notes: str | None = Field(default=None, max_length=1000)

    @field_validator("ifsc_code")
    @classmethod
    def clean_ifsc(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return value.strip().upper()


class AgentRunResponse(BaseModel):
    """Real persisted execution trace for a single agent."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    agent_name: str
    stage: str
    status: str
    risk_contribution: float
    confidence: float
    data_source: str
    evidence: list[dict]
    limitations: list[str]
    output_payload: dict
    execution_ms: int
    created_at: datetime


class RiskReportResponse(BaseModel):
    """Consolidated risk report produced by RiskAssessmentAgent."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    executive_summary: str
    score_breakdown: dict
    recommendations: list[dict]
    limitations: list[str]
    provenance_summary: dict
    created_at: datetime


class FraudAnalysisResponse(BaseModel):
    """Full response for a completed financial fraud analysis."""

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
    risk_report: RiskReportResponse | None = None
    agent_runs: list[AgentRunResponse] = []


class AnalysisSummaryItem(BaseModel):
    """Compact summary item for history and dashboard tables."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    module: str
    status: str
    input_summary: dict
    overall_score: float | None
    risk_level: str | None
    confidence: float | None
    ai_mode: str
    created_at: datetime


class GraphNodeDTO(BaseModel):
    """NetworkX graph node with deterministic 2D coordinates."""

    id: str
    entity_type: str
    label: str
    verification_status: str
    risk_flag_count: int
    degree: int
    centrality: float
    x: float
    y: float


class GraphEdgeDTO(BaseModel):
    """NetworkX directed edge distinguishing direct evidence from inferred links."""

    source: str
    target: str
    relation_type: str
    edge_category: Literal["direct_evidence", "inferred"]
    weight: float
    confidence: float
    provenance: str
    tx_count: int


class NetworkGraphResponse(BaseModel):
    """Graph payload for Fraud Network Visualization."""

    nodes: list[GraphNodeDTO]
    edges: list[GraphEdgeDTO]
    stats: dict


class CommunityReportCreateRequest(BaseModel):
    """User-submitted suspicious entity report (always stored as unverified)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    identifier: str = Field(min_length=3, max_length=160)
    entity_type: Literal["upi_id", "bank_account", "phone", "merchant"] = "upi_id"
    category: Literal[
        "upi_scam",
        "impersonation",
        "refund_fraud",
        "advance_fee",
        "unauthorized_debit",
        "other",
    ] = "upi_scam"
    description: str = Field(min_length=10, max_length=1500)
    evidence_summary: str | None = Field(default=None, max_length=500)


class CommunityReportResponse(BaseModel):
    """Returned community report showing explicit unverified moderation status."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    entity_id: UUID | None
    category: str
    description: str
    moderation_status: str
    created_at: datetime


class FinancialEntitySummary(BaseModel):
    """Masked shared intelligence entity summary."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    entity_type: str
    display_masked: str
    verification_status: str
    risk_flag_count: int
    first_seen_at: datetime
    last_seen_at: datetime
