"""Shared fraud intelligence service: masking, entity registry, and provenance."""

from datetime import datetime, timezone
import re
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_identifier
from app.models.fraud import EntityRelationship, FinancialEntity, Transaction
from app.models.intelligence import CommunityReport, EvidenceItem


def mask_identifier(identifier: str, entity_type: str) -> str:
    """Return a privacy-preserving masked display string for sensitive identifiers."""
    cleaned = identifier.strip()
    if entity_type == "upi_id" and "@" in cleaned:
        local, domain = cleaned.split("@", 1)
        if len(local) <= 2:
            masked_local = local[0] + "***"
        else:
            masked_local = local[:2] + "*" * min(max(len(local) - 3, 2), 6) + local[-1]
        return f"{masked_local}@{domain.lower()}"

    if entity_type == "bank_account":
        digits = re.sub(r"[\s\-]", "", cleaned)
        if len(digits) <= 4:
            return "X" * len(digits)
        return ("X" * (len(digits) - 4)) + digits[-4:]

    if entity_type == "phone":
        digits = re.sub(r"\s+", "", cleaned)
        if len(digits) <= 4:
            return "****"
        return digits[:2] + "*" * (len(digits) - 4) + digits[-2:]

    if len(cleaned) <= 4:
        return cleaned[0] + "***"
    return cleaned[:2] + "***" + cleaned[-2:]


def upsert_financial_entity(
    db: Session,
    *,
    identifier: str,
    entity_type: str,
    metadata_updates: dict | None = None,
) -> FinancialEntity:
    """Find or create a FinancialEntity using keyed HMAC-SHA256 hash."""
    id_hash = hash_identifier(f"{entity_type}:{identifier.strip().lower()}")
    existing = db.scalar(select(FinancialEntity).where(FinancialEntity.identifier_hash == id_hash))
    now = datetime.now(timezone.utc)

    if existing is not None:
        existing.last_seen_at = now
        if metadata_updates:
            merged = dict(existing.entity_metadata or {})
            merged.update(metadata_updates)
            existing.entity_metadata = merged
        db.flush()
        return existing

    entity = FinancialEntity(
        entity_type=entity_type,
        identifier_hash=id_hash,
        display_masked=mask_identifier(identifier, entity_type),
        verification_status="unverified",
        risk_flag_count=0,
        entity_metadata=metadata_updates or {},
        first_seen_at=now,
        last_seen_at=now,
    )
    db.add(entity)
    db.flush()
    return entity


def get_entity_intelligence(db: Session, entity_id: UUID) -> dict:
    """Gather shared intelligence counts and provenance for an entity."""
    entity = db.get(FinancialEntity, entity_id)
    if entity is None:
        return {}

    # Count community reports grouped by moderation_status (never conflating unverified with confirmed)
    report_rows = db.execute(
        select(CommunityReport.moderation_status, func.count(CommunityReport.id))
        .where(CommunityReport.entity_id == entity_id)
        .group_by(CommunityReport.moderation_status)
    ).all()
    report_counts = {status: int(cnt) for status, cnt in report_rows}

    tx_as_receiver = (
        db.scalar(
            select(func.count(Transaction.id)).where(Transaction.receiver_entity_id == entity_id)
        )
        or 0
    )
    tx_as_sender = (
        db.scalar(
            select(func.count(Transaction.id)).where(Transaction.sender_entity_id == entity_id)
        )
        or 0
    )

    recent_evidence_rows = db.execute(
        select(EvidenceItem.evidence_type, EvidenceItem.summary, EvidenceItem.source_label)
        .join(CommunityReport, EvidenceItem.report_id == CommunityReport.id)
        .where(CommunityReport.entity_id == entity_id)
        .order_by(EvidenceItem.created_at.desc())
        .limit(5)
    ).all()

    return {
        "entity_id": str(entity.id),
        "entity_type": entity.entity_type,
        "display_masked": entity.display_masked,
        "verification_status": entity.verification_status,
        "risk_flag_count": entity.risk_flag_count,
        "unverified_report_count": report_counts.get("unverified", 0)
        + report_counts.get("under_review", 0),
        "corroborated_report_count": report_counts.get("corroborated", 0),
        "dismissed_report_count": report_counts.get("dismissed", 0),
        "prior_tx_as_receiver": int(tx_as_receiver),
        "prior_tx_as_sender": int(tx_as_sender),
        "recent_evidence": [
            {
                "evidence_type": row[0],
                "summary": row[1],
                "source_label": row[2],
            }
            for row in recent_evidence_rows
        ],
    }


def record_transaction_relationships(
    db: Session,
    *,
    sender_entity: FinancialEntity,
    receiver_entity: FinancialEntity,
    amount: float,
    analysis_id: UUID,
) -> list[EntityRelationship]:
    """Persist direct transaction edge and optional inferred shared-attribute edges."""
    created: list[EntityRelationship] = []

    # Direct evidence edge from the submitted transaction
    direct_edge = EntityRelationship(
        source_type=sender_entity.entity_type,
        source_id=sender_entity.id,
        target_type=receiver_entity.entity_type,
        target_id=receiver_entity.id,
        relation_type="paid",
        weight=max(round(min(amount / 10000.0, 5.0), 2), 0.5),
        provenance="direct_transaction_submission",
        confidence=0.95,
        evidence_analysis_id=analysis_id,
    )
    db.add(direct_edge)
    created.append(direct_edge)

    # Check for inferred shared attribute (e.g. same IFSC bank prefix or uncommon PSP handle)
    # Kept strictly labeled as inferred with low confidence (never proof of fraud)
    receiver_meta = receiver_entity.entity_metadata or {}
    psp = receiver_meta.get("psp_handle")
    if psp and psp not in {"okaxis", "okhdfcbank", "okicici", "oksbi", "ybl", "ibl", "paytm"}:
        peers = db.scalars(
            select(FinancialEntity)
            .where(
                FinancialEntity.id != receiver_entity.id,
                FinancialEntity.entity_type == "upi_id",
            )
            .limit(50)
        ).all()
        for peer in peers:
            if (peer.entity_metadata or {}).get("psp_handle") == psp:
                inferred_edge = EntityRelationship(
                    source_type=receiver_entity.entity_type,
                    source_id=receiver_entity.id,
                    target_type=peer.entity_type,
                    target_id=peer.id,
                    relation_type="shared_attribute_psp",
                    weight=0.35,
                    provenance="inferred_shared_attribute",
                    confidence=0.25,
                    evidence_analysis_id=analysis_id,
                )
                db.add(inferred_edge)
                created.append(inferred_edge)
                break

    db.flush()
    return created
