"""Shared fraud intelligence and community report models."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from app.models.user import User


class CommunityReport(Base, UUIDPrimaryKeyMixin):
    """User-submitted report stored strictly as unverified until moderated/corroborated."""

    __tablename__ = "community_reports"

    reporter_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    entity_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_entities.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    loan_app_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    moderation_status: Mapped[str] = mapped_column(
        String(32), default="unverified", nullable=False, index=True
    )
    reviewed_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    reporter: Mapped["User"] = relationship(
        back_populates="community_reports", foreign_keys=[reporter_id]
    )
    evidence_items: Mapped[list["EvidenceItem"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )


class EvidenceItem(Base, UUIDPrimaryKeyMixin):
    """Provenance-labeled evidence attached to a community report."""

    __tablename__ = "evidence_items"

    report_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("community_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    evidence_type: Mapped[str] = mapped_column(String(48), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    source_label: Mapped[str] = mapped_column(String(64), default="user_provided", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    report: Mapped["CommunityReport"] = relationship(back_populates="evidence_items")
