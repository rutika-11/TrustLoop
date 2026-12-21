"""Financial fraud entities, transactions, and shared graph relationships."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import DateTime, Float, ForeignKey, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from app.models.analysis import Analysis


class FinancialEntity(Base, UUIDPrimaryKeyMixin):
    """Shared registry node for UPI IDs, bank accounts, phones, domains, or merchants."""

    __tablename__ = "financial_entities"

    entity_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    identifier_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    display_masked: Mapped[str] = mapped_column(String(160), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="unverified", nullable=False, index=True
    )
    risk_flag_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    entity_metadata: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class Transaction(Base, UUIDPrimaryKeyMixin):
    """User-submitted transaction analyzed under the Financial Fraud module."""

    __tablename__ = "transactions"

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
    sender_entity_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_entities.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    receiver_entity_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_entities.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    channel: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    transaction_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    frequency_24h: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    features: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    analysis: Mapped["Analysis"] = relationship(back_populates="transaction")


class EntityRelationship(Base, UUIDPrimaryKeyMixin):
    """Directed edge powering the NetworkX shared fraud intelligence graph."""

    __tablename__ = "entity_relationships"

    source_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    target_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    relation_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    provenance: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    evidence_analysis_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("analyses.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
