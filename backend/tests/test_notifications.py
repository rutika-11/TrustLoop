"""Tests for Phase 4A Notification Service, Preferences, Deduplication, and Ownership."""

from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.notification_service import (
    create_notification,
    notify_analysis_outcome,
    notify_moderation_update,
)


def _register_user(client: TestClient, email: str) -> tuple[str, dict[str, str]]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Notif User", "email": email, "password": "Password123"},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data["user"]["id"], {"Authorization": f"Bearer {data['tokens']['access_token']}"}


def test_notification_preferences_preserve_existing_and_block_role_escalation(
    client: TestClient,
) -> None:
    _, headers = _register_user(client, "prefs@example.com")

    # Update notification preferences while preserving existing keys
    patch = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={
            "preferences": {
                "notify_analysis_complete": True,
                "notify_high_risk": False,
            }
        },
    )
    assert patch.status_code == 200, patch.text
    prefs = patch.json()["preferences"]
    assert prefs["notify_analysis_complete"] is True
    assert prefs["notify_high_risk"] is False
    assert prefs["email_alerts"] is True
    assert prefs["show_provenance_badges"] is True

    # Non-boolean notification preference rejected
    bad_pref = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"preferences": {"notify_high_risk": "yes"}},
    )
    assert bad_pref.status_code == 422

    # Role escalation attempt rejected
    bad_role = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"role": "admin"},
    )
    assert bad_role.status_code == 422


def test_high_risk_and_preference_driven_notifications(client: TestClient) -> None:
    _, headers = _register_user(client, "alerts@example.com")

    # 1. Default prefs: high-risk fraud creates warning/critical notification
    high_resp = client.post(
        "/api/v1/fraud/analyze",
        headers=headers,
        json={
            "amount": 75000,
            "currency": "INR",
            "channel": "upi",
            "transaction_time": "2026-12-21T02:10:00Z",
            "frequency_24h": 8,
            "sender_identifier": "u1@okaxis",
            "sender_type": "upi_id",
            "receiver_identifier": "rbi.kycrefund999111@unknownpsp",
            "receiver_type": "upi_id",
            "receiver_name": "RBI Refund Desk",
            "description": "Urgent KYC refund processing fee",
        },
    )
    assert high_resp.status_code == 201

    # Low-risk loan app does NOT notify when notify_analysis_complete=False (default)
    low_resp = client.post(
        "/api/v1/loans/analyze",
        headers=headers,
        json={"app_name": "QuietLoanApp", "permissions": ["CAMERA"]},
    )
    assert low_resp.status_code == 201

    list_resp = client.get("/api/v1/notifications", headers=headers)
    assert list_resp.status_code == 200
    body = list_resp.json()
    assert body["total"] == 1
    assert body["unread_count"] == 1
    assert body["items"][0]["severity"] in ("high", "critical")

    # 2. Enable notify_analysis_complete -> low-risk analysis now creates info notification
    client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"preferences": {"notify_analysis_complete": True}},
    )
    low_resp2 = client.post(
        "/api/v1/loans/analyze",
        headers=headers,
        json={"app_name": "CompleteNotifyApp", "permissions": ["INTERNET"]},
    )
    assert low_resp2.status_code == 201

    list_resp2 = client.get("/api/v1/notifications?severity=info", headers=headers)
    assert list_resp2.status_code == 200
    assert list_resp2.json()["total"] == 1
    assert list_resp2.json()["items"][0]["severity"] == "info"


def test_notification_deduplication_and_moderation_interface(
    client: TestClient,
    db_session: Session,
) -> None:
    user_id_str, headers = _register_user(client, "dedup@example.com")
    user_id = UUID(user_id_str)
    analysis_id = uuid4()

    first = notify_analysis_outcome(
        db_session,
        user_id=user_id,
        analysis_id=analysis_id,
        module="financial_fraud",
        risk_level="high",
        overall_score=72.0,
        target_label="sc***@psp",
    )
    second = notify_analysis_outcome(
        db_session,
        user_id=user_id,
        analysis_id=analysis_id,
        module="financial_fraud",
        risk_level="high",
        overall_score=72.0,
        target_label="sc***@psp",
    )
    assert first is not None
    assert second is None  # Deduplicated

    mod_notif = notify_moderation_update(
        db_session,
        user_id=user_id,
        report_id=uuid4(),
        moderation_status="corroborated",
        target_label="sc***@psp",
    )
    assert mod_notif is not None
    db_session.commit()

    res = client.get("/api/v1/notifications", headers=headers)
    assert res.status_code == 200
    assert res.json()["total"] == 2


def test_notification_read_all_filters_and_cross_user_isolation(
    client: TestClient,
    db_session: Session,
) -> None:
    uid_a_str, headers_a = _register_user(client, "notifa@example.com")
    _, headers_b = _register_user(client, "notifb@example.com")
    uid_a = UUID(uid_a_str)

    n1 = create_notification(
        db_session,
        user_id=uid_a,
        severity="warning",
        title="Warning Alert 1",
        body="First alert body",
        link_path="/fraud-detection",
    )
    n2 = create_notification(
        db_session,
        user_id=uid_a,
        severity="critical",
        title="Critical Alert 2",
        body="Second alert body",
        link_path="/loan-security",
    )
    db_session.commit()
    assert n1 is not None and n2 is not None

    # User B sees 0 notifications and cannot mark User A's notification as read
    b_list = client.get("/api/v1/notifications", headers=headers_b)
    assert b_list.status_code == 200
    assert b_list.json()["total"] == 0

    b_patch = client.patch(f"/api/v1/notifications/{n1.id}/read", headers=headers_b)
    assert b_patch.status_code == 404

    # User A marks n1 as read, filters unread_only=true, then marks all read
    a_patch = client.patch(f"/api/v1/notifications/{n1.id}/read", headers=headers_a)
    assert a_patch.status_code == 200
    assert a_patch.json()["is_read"] is True

    unread = client.get("/api/v1/notifications?unread_only=true", headers=headers_a)
    assert unread.status_code == 200
    assert unread.json()["total"] == 1
    assert unread.json()["unread_count"] == 1
    assert unread.json()["items"][0]["id"] == str(n2.id)

    read_all = client.post("/api/v1/notifications/read-all", headers=headers_a)
    assert read_all.status_code == 200
    assert read_all.json()["updated_count"] == 1
    assert read_all.json()["unread_count"] == 0


def test_high_critical_severities_separate_analyses_and_legacy_defaults(
    client: TestClient,
    db_session: Session,
) -> None:
    from app.models.user import User
    from app.services.notification_service import resolve_notification_preferences

    uid_str, headers = _register_user(client, "sev_sep@example.com")
    uid = UUID(uid_str)

    # Legacy user preferences missing notification keys get sensible defaults
    user_row = db_session.get(User, uid)
    user_row.preferences = {"email_alerts": True}
    db_session.commit()
    defaults = resolve_notification_preferences(user_row)
    assert defaults == {
        "notify_high_risk": True,
        "notify_analysis_complete": False,
        "notify_moderation_updates": True,
    }

    # Two SEPARATE high-risk analyses with identical score/title must BOTH create notifications
    a1, a2 = uuid4(), uuid4()
    n_high_1 = notify_analysis_outcome(
        db_session,
        user_id=uid,
        analysis_id=a1,
        module="financial_fraud",
        risk_level="high",
        overall_score=68.0,
        target_label="id***@psp",
    )
    n_high_2 = notify_analysis_outcome(
        db_session,
        user_id=uid,
        analysis_id=a2,
        module="financial_fraud",
        risk_level="high",
        overall_score=68.0,
        target_label="id***@psp",
    )
    # Critical analysis
    n_crit = notify_analysis_outcome(
        db_session,
        user_id=uid,
        analysis_id=uuid4(),
        module="loan_security",
        risk_level="critical",
        overall_score=91.0,
        target_label="PredatoryLoanApp",
    )
    # Two separate moderation reports must also NOT collide
    m1 = notify_moderation_update(
        db_session,
        user_id=uid,
        report_id=uuid4(),
        moderation_status="corroborated",
        target_label="id***@psp",
    )
    m2 = notify_moderation_update(
        db_session,
        user_id=uid,
        report_id=uuid4(),
        moderation_status="corroborated",
        target_label="id***@psp",
    )
    db_session.commit()

    assert n_high_1 is not None and n_high_1.severity == "high"
    assert n_high_2 is not None and n_high_2.severity == "high"
    assert n_crit is not None and n_crit.severity == "critical"
    assert m1 is not None and m2 is not None

    high_only = client.get("/api/v1/notifications?severity=high", headers=headers)
    assert high_only.status_code == 200
    assert high_only.json()["total"] == 4  # 2 high analyses + 2 corroborated moderation updates

    crit_only = client.get("/api/v1/notifications?severity=critical", headers=headers)
    assert crit_only.status_code == 200
    assert crit_only.json()["total"] == 1

    # Multiple manual notifications with idempotency_key=None are allowed
    m_null_1 = create_notification(
        db_session,
        user_id=uid,
        severity="info",
        title="Manual Notice",
        body="First manual notice",
        idempotency_key=None,
    )
    m_null_2 = create_notification(
        db_session,
        user_id=uid,
        severity="info",
        title="Manual Notice",
        body="Second manual notice",
        idempotency_key=None,
    )
    db_session.commit()
    assert m_null_1 is not None and m_null_2 is not None
    assert m_null_1.id != m_null_2.id
