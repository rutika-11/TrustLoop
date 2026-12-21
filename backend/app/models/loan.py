"""Loan app security, document, and lender registry models."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import DateTime, Float, ForeignKey, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from app.models.analysis import Analysis


class LenderRegistryEntry(Base, UUIDPrimaryKeyMixin):
    """Reference catalog of lending entities with explicit source provenance."""

    __tablename__ = "lender_registry"

    legal_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    registration_id: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    category: Mapped[str] = mapped_column(String(64), default="nbfc", nullable=False)
    official_domains: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(40), default="demo_reference", nullable=False, index=True
    )
    source_note: Mapped[str] = mapped_column(Text, nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class LoanApp(Base, UUIDPrimaryKeyMixin):
    """User-submitted loan application inspected for security and predatory terms."""

    __tablename__ = "loan_apps"

    analysis_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("analyses.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    app_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    package_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    website_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    claimed_lender: Mapped[str | None] = mapped_column(String(200), nullable=True)
    matched_lender_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lender_registry.id", ondelete="SET NULL"),
        nullable=True,
    )
    permissions: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    stated_interest_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    processing_fee_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    tenure_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    principal_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    privacy_policy_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    terms_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    analysis: Mapped["Analysis"] = relationship(back_populates="loan_app")
    documents: Mapped[list["LoanDocument"]] = relationship(
        back_populates="loan_app", cascade="all, delete-orphan"
    )


class LoanDocument(Base, UUIDPrimaryKeyMixin):
    """Metadata and extracted text for an uploaded loan agreement or privacy document."""

    __tablename__ = "loan_documents"

    loan_app_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("loan_apps.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    parse_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    loan_app: Mapped["LoanApp"] = relationship(back_populates="documents")
