"""Tests for Phase 4B Admin Moderation, Entity Review, Lender Registry, Audit Logs, and RBAC."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.db.promote_admin import promote_user_to_admin


def _register_and_token(client: TestClient, email: str) -> tuple[str, dict[str, str]]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Test User", "email": email, "password": "Password123"},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data["user"]["id"], {"Authorization": f"Bearer {data['tokens']['access_token']}"}


def _create_admin_headers(client: TestClient, db_session: Session, email: str) -> dict[str, str]:
    _register_and_token(client, email)
    promote_user_to_admin(db_session, email=email, confirmed=True)
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['tokens']['access_token']}"}


def test_admin_rbac_and_promote_safeguards(
    client: TestClient,
    db_session: Session,
) -> None:
    _, user_headers = _register_and_token(client, "regular@example.com")

    # Unauthenticated -> 401
    for path in (
        "/api/v1/admin/overview",
        "/api/v1/admin/reports",
        "/api/v1/admin/entities",
        "/api/v1/admin/lenders",
        "/api/v1/admin/analyses",
        "/api/v1/admin/audit-logs",
    ):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=user_headers).status_code == 403

    # Promotion requires confirmation and existing account
    with pytest.raises(RuntimeError):
        promote_user_to_admin(db_session, email="regular@example.com", confirmed=False)
    with pytest.raises(LookupError):
        promote_user_to_admin(db_session, email="missing@example.com", confirmed=True)


def test_admin_report_moderation_entity_review_and_audit_logs(
    client: TestClient,
    db_session: Session,
) -> None:
    _, user_headers = _register_and_token(client, "reporter@example.com")
    admin_headers = _create_admin_headers(client, db_session, "admin_mod@example.com")

    # Submit a fraud analysis + community report as normal user
    fraud = client.post(
        "/api/v1/fraud/analyze",
        headers=user_headers,
        json={
            "amount": 55000,
            "currency": "INR",
            "channel": "upi",
            "transaction_time": "2026-12-21T02:15:00Z",
            "frequency_24h": 6,
            "sender_identifier": "victim@okaxis",
            "sender_type": "upi_id",
            "receiver_identifier": "rbi.kycrefund123456@unknownpsp",
            "receiver_type": "upi_id",
            "receiver_name": "RBI Refund Desk",
            "description": "Urgent KYC refund processing fee",
        },
    )
    assert fraud.status_code == 201

    rep = client.post(
        "/api/v1/intelligence/reports",
        headers=user_headers,
        json={
            "identifier": "rbi.kycrefund123456@unknownpsp",
            "entity_type": "upi_id",
            "category": "impersonation",
            "description": "Requested upfront fee via fake RBI handle.",
            "evidence_summary": "Chat screenshot saved.",
        },
    )
    assert rep.status_code == 201
    report_id = rep.json()["id"]
    entity_id = rep.json()["entity_id"]

    # Overview reflects real counts
    ov = client.get("/api/v1/admin/overview", headers=admin_headers)
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["total_users"] == 2
    assert ov_data["total_analyses"] == 1
    assert ov_data["financial_fraud_analyses"] == 1
    assert ov_data["pending_community_reports"] == 1

    # Moderation: unverified -> under_review -> corroborated
    r_list = client.get("/api/v1/admin/reports?moderation_status=unverified", headers=admin_headers)
    assert r_list.status_code == 200 and len(r_list.json()) == 1

    step1 = client.patch(
        f"/api/v1/admin/reports/{report_id}/moderate",
        headers=admin_headers,
        json={"moderation_status": "under_review", "review_note": "Checking evidence"},
    )
    assert step1.status_code == 200
    assert step1.json()["moderation_status"] == "under_review"

    step2 = client.patch(
        f"/api/v1/admin/reports/{report_id}/moderate",
        headers=admin_headers,
        json={"moderation_status": "corroborated", "review_note": "Evidence matches pattern"},
    )
    assert step2.status_code == 200
    assert step2.json()["moderation_status"] == "corroborated"
    # Corroborating report keeps entity verification_status logically distinct until admin reviews entity
    assert step2.json()["entity_verification_status"] == "unverified"

    # Duplicate/invalid transition from terminal status rejected with 409
    bad_trans = client.patch(
        f"/api/v1/admin/reports/{report_id}/moderate",
        headers=admin_headers,
        json={"moderation_status": "dismissed"},
    )
    assert bad_trans.status_code == 409

    # Original reporter received moderation notification
    notifs = client.get("/api/v1/notifications?event_type=moderation_update", headers=user_headers)
    assert notifs.status_code == 200
    assert any(n["event_type"] == "moderation_update" for n in notifs.json()["items"])

    # Admin updates entity verification status separately; identifier_hash never exposed
    ents = client.get("/api/v1/admin/entities?flagged_only=true", headers=admin_headers)
    assert ents.status_code == 200
    assert len(ents.json()) >= 1
    assert "identifier_hash" not in str(ents.json())

    ent_patch = client.patch(
        f"/api/v1/admin/entities/{entity_id}",
        headers=admin_headers,
        json={"verification_status": "corroborated", "review_note": "Confirmed repeat pattern"},
    )
    assert ent_patch.status_code == 200
    assert ent_patch.json()["verification_status"] == "corroborated"

    # Audit logs record admin actions & mask emails; audit logs are immutable via API
    logs = client.get("/api/v1/admin/audit-logs?action=admin.", headers=admin_headers)
    assert logs.status_code == 200
    assert len(logs.json()) >= 3

    all_logs = client.get("/api/v1/admin/audit-logs", headers=admin_headers)
    assert "reporter@example.com" not in str(all_logs.json())
    assert client.delete("/api/v1/admin/audit-logs").status_code == 405


def test_admin_lender_registry_crud_and_safe_archiving(
    client: TestClient,
    db_session: Session,
) -> None:
    _, user_headers = _register_and_token(client, "loan_user@example.com")
    admin_headers = _create_admin_headers(client, db_session, "admin_lender@example.com")

    # Invalid domain rejected
    bad_lender = client.post(
        "/api/v1/admin/lenders",
        headers=admin_headers,
        json={
            "legal_name": "Bad Domain NBFC",
            "official_domains": ["http://localhost/bad"],
            "source_type": "demo_reference",
            "source_note": "Demo entry",
        },
    )
    assert bad_lender.status_code == 422

    # Create two lenders
    l1 = client.post(
        "/api/v1/admin/lenders",
        headers=admin_headers,
        json={
            "legal_name": "Trusted Demo Finance Ltd",
            "registration_id": "N-99.00001",
            "category": "nbfc",
            "official_domains": ["trusteddemo.in"],
            "source_type": "demo_reference",
            "source_note": "Synthetic demo reference entry.",
        },
    )
    assert l1.status_code == 201, l1.text
    l1_id = l1.json()["id"]

    l2 = client.post(
        "/api/v1/admin/lenders",
        headers=admin_headers,
        json={
            "legal_name": "Unreferenced Demo Lender",
            "registration_id": "N-99.00002",
            "official_domains": ["unreferenced.in"],
            "source_type": "demo_reference",
            "source_note": "Synthetic unreferenced entry.",
        },
    )
    assert l2.status_code == 201
    l2_id = l2.json()["id"]

    # Update l1
    upd = client.patch(
        f"/api/v1/admin/lenders/{l1_id}",
        headers=admin_headers,
        json={"official_domains": ["trusteddemo.in", "portal.trusteddemo.in"]},
    )
    assert upd.status_code == 200
    assert len(upd.json()["official_domains"]) == 2

    # Run a loan analysis matching l1 so LoanApp references l1
    loan = client.post(
        "/api/v1/loans/analyze",
        headers=user_headers,
        json={
            "app_name": "TrustedDemoApp",
            "claimed_lender": "Trusted Demo Finance Ltd",
            "website_url": "https://trusteddemo.in",
        },
    )
    assert loan.status_code == 201

    # Deleting referenced l1 soft-archives it; deleting unreferenced l2 deletes it
    del_l1 = client.delete(f"/api/v1/admin/lenders/{l1_id}", headers=admin_headers)
    assert del_l1.status_code == 200
    assert del_l1.json()["action"] == "archived"

    del_l2 = client.delete(f"/api/v1/admin/lenders/{l2_id}", headers=admin_headers)
    assert del_l2.status_code == 200
    assert del_l2.json()["action"] == "deleted"

    # Admin analyses monitoring works and returns masked summaries
    mon = client.get("/api/v1/admin/analyses?module=loan_security", headers=admin_headers)
    assert mon.status_code == 200
    assert len(mon.json()) == 1
