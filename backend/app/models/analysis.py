"""Analysis run, real agent execution trace, and risk report models."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from app.models.fraud import Transaction
    from app.models.loan import LoanApp
    from app.models.user import User


class Analysis(Base, UUIDPrimaryKeyMixin):
    """Parent record for a financial fraud or loan security analysis."""

    __tablename__ = "analyses"

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    module: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    input_summary: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    demo_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ai_mode: Mapped[str] = mapped_column(
        String(40), default="deterministic_fallback", nullable=False
    )
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_level: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="analyses")
    agent_runs: Mapped[list["AgentRun"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    risk_report: Mapped["RiskReport | None"] = relationship(
        back_populates="analysis", uselist=False, cascade="all, delete-orphan"
    )
    transaction: Mapped["Transaction | None"] = relationship(
        back_populates="analysis", uselist=False, cascade="all, delete-orphan"
    )
    loan_app: Mapped["LoanApp | None"] = relationship(
        back_populates="analysis", uselist=False, cascade="all, delete-orphan"
    )


class AgentRun(Base, UUIDPrimaryKeyMixin):
    """Persisted execution record for a single backend AI agent."""

    __tablename__ = "agent_runs"

    analysis_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    input_snapshot: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    output_payload: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    evidence: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    risk_contribution: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    data_source: Mapped[str] = mapped_column(String(64), nullable=False)
    limitations: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    execution_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    analysis: Mapped["Analysis"] = relationship(back_populates="agent_runs")


class RiskReport(Base, UUIDPrimaryKeyMixin):
    """Consolidated human-readable risk report generated for an analysis."""

    __tablename__ = "risk_reports"

    analysis_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("analyses.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    executive_summary: Mapped[str] = mapped_column(Text, nullable=False)
    score_breakdown: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    recommendations: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    limitations: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    provenance_summary: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    analysis: Mapped["Analysis"] = relationship(back_populates="risk_report")
