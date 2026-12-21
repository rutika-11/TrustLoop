"""Tests for Phase 2 Multi-Agent Core, ML Predictor, Rule Engine, and Fraud APIs."""

from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.agents.base import AgentContext, BaseAgent
from app.agents.orchestrator import CentralOrchestratorAgent
from app.agents.transaction_agent import TransactionAnalysisAgent
from app.ml.features import extract_transaction_features
from app.ml.predictor import predict_transaction_risk
from app.schemas.fraud import FraudAnalyzeRequest


def _register_and_get_headers(client: TestClient, email: str = "analyst@example.com") -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Fraud Analyst",
            "email": email,
            "password": "Password123",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_ml_predictor_returns_synthetic_demo_provenance() -> None:
    features = extract_transaction_features(
        amount=95000.0,
        channel="upi",
        transaction_time=datetime(2026, 12, 21, 2, 30, tzinfo=timezone.utc),
        frequency_24h=8,
        description="Urgent KYC refund fee",
        receiver_prior_flags=2,
    )
    result = predict_transaction_risk(features)
    assert 0.0 <= result.ml_risk_score <= 100.0
    assert result.data_source == "ml_synthetic_demo"
    assert len(result.top_contributors) > 0


@pytest.mark.asyncio
async def test_transaction_agent_scores_high_risk_pattern(db_session: Session) -> None:
    agent = TransactionAnalysisAgent()
    ctx = AgentContext(
        analysis_id=uuid4(),
        user_id=uuid4(),
        db=db_session,
        amount=120000.0,
        currency="INR",
        channel="upi",
        transaction_time=datetime(2026, 12, 21, 2, 10, tzinfo=timezone.utc),
        frequency_24h=9,
        sender_identifier="sender@okaxis",
        sender_type="upi_id",
        receiver_identifier="rbi.refund99@fastpay",
        receiver_type="upi_id",
        description="Urgent KYC lottery refund",
    )
    res = await agent.run(ctx)
    assert res.status == "completed"
    assert res.risk_contribution >= 55.0
    assert "ml_synthetic_demo" in res.data_source
    assert len(res.limitations) >= 1


@pytest.mark.asyncio
async def test_orchestrator_handles_specialist_failure_gracefully(
    client: TestClient,
    db_session: Session,
) -> None:
    class FailingAgent(BaseAgent):
        name = "AccountIntelligenceAgent"
        stage = "specialist_account"

        async def run(self, context: AgentContext):
            raise RuntimeError("Simulated external lookup failure")

    # Create a real user via API first
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Graceful User", "email": "grace@example.com", "password": "Password123"},
    )
    user_id = reg.json()["user"]["id"]

    from uuid import UUID

    orch = CentralOrchestratorAgent(
        specialists=[TransactionAnalysisAgent(), FailingAgent()]
    )
    payload = FraudAnalyzeRequest(
        amount=15000.0,
        currency="INR",
        channel="upi",
        transaction_time=datetime(2026, 12, 21, 14, 0, tzinfo=timezone.utc),
        frequency_24h=1,
        sender_identifier="alice@okaxis",
        sender_type="upi_id",
        receiver_identifier="bob@oksbi",
        receiver_type="upi_id",
        description="Lunch split",
    )
    analysis = await orch.analyze_transaction(db=db_session, user_id=UUID(user_id), payload=payload)
    assert analysis.status == "completed"
    assert analysis.overall_score is not None
    failed_runs = [r for r in analysis.agent_runs if r.status == "failed"]
    assert len(failed_runs) == 1
    assert any("did not complete" in lim for lim in analysis.risk_report.limitations)


def test_fraud_analyze_endpoint_end_to_end(client: TestClient) -> None:
    headers = _register_and_get_headers(client, "e2e@example.com")

    # High-risk synthetic input
    suspicious_resp = client.post(
        "/api/v1/fraud/analyze",
        headers=headers,
        json={
            "amount": 60000,
            "currency": "INR",
            "channel": "upi",
            "transaction_time": "2026-12-21T01:45:00Z",
            "frequency_24h": 7,
            "sender_identifier": "user1@okhdfcbank",
            "sender_type": "upi_id",
            "receiver_identifier": "rbi.kycrefund123456@unknownpsp",
            "receiver_type": "upi_id",
            "receiver_name": "RBI Refund Desk",
            "description": "Urgent KYC refund processing fee",
        },
    )
    assert suspicious_resp.status_code == 201, suspicious_resp.text
    body = suspicious_resp.json()
    assert body["status"] == "completed"
    assert body["overall_score"] >= 50.0
    assert body["risk_level"] in ("high", "critical")
    assert len(body["agent_runs"]) == 5  # Orchestrator + 3 specialists + RiskAssessmentAgent
    assert body["risk_report"]["provenance_summary"]["verification_status"] == "unverified"

    # Low-risk input
    benign_resp = client.post(
        "/api/v1/fraud/analyze",
        headers=headers,
        json={
            "amount": 450,
            "currency": "INR",
            "channel": "upi",
            "transaction_time": "2026-12-21T13:15:00Z",
            "frequency_24h": 1,
            "sender_identifier": "user1@okhdfcbank",
            "sender_type": "upi_id",
            "receiver_identifier": "coffee.corner@okicici",
            "receiver_type": "upi_id",
            "description": "Coffee",
        },
    )
    assert benign_resp.status_code == 201, benign_resp.text
    assert benign_resp.json()["overall_score"] < body["overall_score"]

    # History & dashboard endpoints reflect real DB records
    hist = client.get("/api/v1/fraud/history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()) == 2

    dash = client.get("/api/v1/users/me/dashboard", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["total_analyses"] == 2
    assert dash.json()["high_risk_count"] >= 1


def test_cross_user_analysis_isolation_and_input_validation(client: TestClient) -> None:
    headers_a = _register_and_get_headers(client, "usera@example.com")
    headers_b = _register_and_get_headers(client, "userb@example.com")

    create_resp = client.post(
        "/api/v1/fraud/analyze",
        headers=headers_a,
        json={
            "amount": 5000,
            "currency": "INR",
            "channel": "upi",
            "transaction_time": "2026-12-21T10:00:00Z",
            "frequency_24h": 1,
            "sender_identifier": "secret.sender.9876@okaxis",
            "sender_type": "upi_id",
            "receiver_identifier": "secret.receiver.1234@okicici",
            "receiver_type": "upi_id",
        },
    )
    assert create_resp.status_code == 201
    analysis_id = create_resp.json()["id"]
    summary_str = str(create_resp.json()["input_summary"])
    assert "secret.sender.9876" not in summary_str
    assert "secret.receiver.1234" not in summary_str

    # User B must not access User A's private analysis
    forbidden_read = client.get(f"/api/v1/fraud/analyses/{analysis_id}", headers=headers_b)
    assert forbidden_read.status_code == 404

    # Invalid inputs (negative amount, too-short identifier)
    bad_amount = client.post(
        "/api/v1/fraud/analyze",
        headers=headers_a,
        json={
            "amount": -100,
            "currency": "INR",
            "channel": "upi",
            "transaction_time": "2026-12-21T10:00:00Z",
            "sender_identifier": "ab",
            "receiver_identifier": "cd",
        },
    )
    assert bad_amount.status_code == 422
