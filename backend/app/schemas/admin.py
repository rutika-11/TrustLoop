"""Pydantic v2 schemas for Admin Moderation, Entity Review, Lender Registry, and Audit Logs."""

from datetime import datetime
import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

DOMAIN_REGEX = re.compile(r"^(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$")


class AuditLogResponse(BaseModel):
    """Sanitized administrative and security audit log entry."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: UUID | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    details: dict
    created_at: datetime


class AdminOverviewResponse(BaseModel):
    """Real database-backed platform statistics for administrators."""

    total_users: int
    total_analyses: int
    financial_fraud_analyses: int
    loan_security_analyses: int
    risk_distribution: dict[str, int]
    pending_community_reports: int
    flagged_financial_entities: int
    lender_registry_count: int
    recent_moderation_activity: list[AuditLogResponse]


class AdminEvidenceItem(BaseModel):
    """Provenance-labeled evidence attached to a community report."""

    evidence_type: str
    summary: str
    source_label: str


class AdminReportItem(BaseModel):
    """Community report item for admin moderation queue."""

    id: UUID
    entity_id: UUID | None = None
    entity_masked: str | None = None
    entity_verification_status: str | None = None
    loan_app_name: str | None = None
    category: str
    description: str
    moderation_status: str
    reviewed_by: UUID | None = None
    reviewed_at: datetime | None = None
    created_at: datetime
    evidence_items: list[AdminEvidenceItem] = []


class ModerateReportRequest(BaseModel):
    """Admin moderation transition request."""

    model_config = ConfigDict(str_strip_whitespace=True)

    moderation_status: Literal["under_review", "corroborated", "dismissed"]
    review_note: str | None = Field(default=None, max_length=500)


class AdminEntityItem(BaseModel):
    """Masked financial entity summary for admin review."""

    id: UUID
    entity_type: str
    display_masked: str
    verification_status: str
    risk_flag_count: int
    unverified_report_count: int
    corroborated_report_count: int
    first_seen_at: datetime
    last_seen_at: datetime


class UpdateEntityStatusRequest(BaseModel):
    """Admin entity verification status update."""

    model_config = ConfigDict(str_strip_whitespace=True)

    verification_status: Literal["unverified", "under_review", "corroborated", "dismissed"]
    review_note: str | None = Field(default=None, max_length=500)


class LenderRegistryResponse(BaseModel):
    """Lender registry entry with explicit source provenance."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    legal_name: str
    registration_id: str | None = None
    category: str
    official_domains: list[str]
    source_type: str
    source_note: str
    last_verified_at: datetime | None = None
    created_at: datetime


def _validate_domains(domains: list[str]) -> list[str]:
    cleaned: list[str] = []
    for raw in domains:
        d = raw.strip().lower().rstrip(".")
        if not d:
            continue
        if not DOMAIN_REGEX.match(d):
            raise ValueError(f"Invalid official domain '{raw}'. Provide bare domain like 'example.com'.")
        if d not in cleaned:
            cleaned.append(d)
    return cleaned


class LenderCreateRequest(BaseModel):
    """Create a lender registry entry with strict provenance labeling."""

    model_config = ConfigDict(str_strip_whitespace=True)

    legal_name: str = Field(min_length=2, max_length=200)
    registration_id: str | None = Field(default=None, max_length=100)
    category: Literal["nbfc", "scheduled_bank", "cooperative_bank", "fintech_partner"] = "nbfc"
    official_domains: list[str] = Field(default_factory=list, max_length=20)
    source_type: Literal["demo_reference", "external_verified"] = "demo_reference"
    source_note: str = Field(min_length=5, max_length=500)

    @field_validator("official_domains")
    @classmethod
    def check_domains(cls, value: list[str]) -> list[str]:
        return _validate_domains(value)


class LenderUpdateRequest(BaseModel):
    """Update an existing lender registry entry."""

    model_config = ConfigDict(str_strip_whitespace=True)

    legal_name: str | None = Field(default=None, min_length=2, max_length=200)
    registration_id: str | None = Field(default=None, max_length=100)
    category: Literal["nbfc", "scheduled_bank", "cooperative_bank", "fintech_partner"] | None = None
    official_domains: list[str] | None = Field(default=None, max_length=20)
    source_type: Literal["demo_reference", "external_verified"] | None = None
    source_note: str | None = Field(default=None, min_length=5, max_length=500)

    @field_validator("official_domains")
    @classmethod
    def check_domains(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _validate_domains(value)


class LenderDeleteResponse(BaseModel):
    """Result of deleting or archiving a lender registry entry."""

    id: UUID
    action: Literal["deleted", "archived"]
    message: str


class AdminAnalysisItem(BaseModel):
    """Masked platform analysis summary for admin monitoring."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    module: str
    status: str
    overall_score: float | None = None
    risk_level: str | None = None
    confidence: float | None = None
    ai_mode: str
    input_summary: dict
    created_at: datetime
