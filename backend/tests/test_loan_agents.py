"""Tests for Phase 3 Loan App Security agents, SSRF protection, and document parsing."""

from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.agents.base import LoanAgentContext
from app.agents.financial_terms_agent import FinancialTermsAgent
from app.agents.lender_agent import LendingPartnerVerificationAgent
from app.agents.loan_risk_agent import LoanRiskAssessmentAgent
from app.agents.permission_agent import PermissionAnalysisAgent
from app.agents.privacy_agent import PrivacyAnalysisAgent
from app.core.exceptions import AppError
from app.services.document_parser import parse_uploaded_document
from app.services.url_fetcher import validate_public_http_url


def _register_headers(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Loan Tester", "email": email, "password": "Password123"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['tokens']['access_token']}"}


@pytest.mark.asyncio
async def test_permission_agent_distinguishes_justified_vs_excessive(db_session: Session) -> None:
    agent = PermissionAnalysisAgent()
    ctx_safe = LoanAgentContext(
        analysis_id=uuid4(),
        user_id=uuid4(),
        db=db_session,
        app_name="CleanLend",
        permissions=["CAMERA", "INTERNET"],
    )
    res_safe = await agent.run(ctx_safe)
    assert res_safe.risk_contribution == 0.0
    assert len(res_safe.output_payload["justified_permissions"]) == 2

    ctx_risky = LoanAgentContext(
        analysis_id=uuid4(),
        user_id=uuid4(),
        db=db_session,
        app_name="HarassLend",
        permissions=["READ_CONTACTS", "READ_CALL_LOG", "READ_SMS", "READ_MEDIA_IMAGES"],
    )
    res_risky = await agent.run(ctx_risky)
    assert res_risky.risk_contribution >= 75.0
    assert any(ev["signal"] == "PERM_HARASSMENT_BUNDLE" for ev in res_risky.evidence)


@pytest.mark.asyncio
async def test_financial_terms_agent_effective_apr_and_predatory_clauses(db_session: Session) -> None:
    agent = FinancialTermsAgent()
    ctx = LoanAgentContext(
        analysis_id=uuid4(),
        user_id=uuid4(),
        db=db_session,
        app_name="TrapLoan",
        stated_interest_rate=24.0,
        processing_fee_pct=15.0,
        tenure_days=7,
        terms_text="Security deposit required before disbursal. Late penalty 2% per day.",
    )
    res = await agent.run(ctx)
    assert res.output_payload["effective_apr_pct"] > 500.0
    assert res.risk_contribution >= 75.0


@pytest.mark.asyncio
async def test_privacy_agent_flags_excessive_collection_and_missing_grievance(
    db_session: Session,
) -> None:
    agent = PrivacyAnalysisAgent()
    ctx = LoanAgentContext(
        analysis_id=uuid4(),
        user_id=uuid4(),
        db=db_session,
        app_name="DataGrabLoan",
        privacy_policy_text="We collect your contacts and call log and sell your data to marketing partners indefinitely.",
    )
    res = await agent.run(ctx)
    assert res.risk_contribution >= 70.0
    assert res.output_payload["has_grievance_disclosure"] is False


@pytest.mark.asyncio
async def test_lender_agent_handles_unknown_lender_without_claiming_fraud(
    db_session: Session,
) -> None:
    agent = LendingPartnerVerificationAgent()
    ctx_unknown = LoanAgentContext(
        analysis_id=uuid4(),
        user_id=uuid4(),
        db=db_session,
        app_name="RegionalCredit",
        claimed_lender="Regional Microfinance Co",
    )
    res_unknown = await agent.run(ctx_unknown)
    assert res_unknown.output_payload["lender_verification_status"] == "unverified_claim"
    assert res_unknown.risk_contribution < 25.0  # Unknown != fraud

    ctx_mismatch = LoanAgentContext(
        analysis_id=uuid4(),
        user_id=uuid4(),
        db=db_session,
        app_name="FakeBajaj",
        claimed_lender="Bajaj Finance Limited",
        website_url="https://fake-bajaj-loan-portal.example",
    )
    res_mismatch = await agent.run(ctx_mismatch)
    assert res_mismatch.output_payload["lender_verification_status"] == "domain_mismatch"
    assert res_mismatch.risk_contribution >= 40.0


def test_ssrf_url_validation_blocks_private_and_metadata_targets() -> None:
    for unsafe in (
        "http://localhost:8000/admin",
        "http://127.0.0.1/secret",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/internal",
        "http://192.168.1.1/",
        "file:///etc/passwd",
        "ftp://example.com/file",
    ):
        with pytest.raises(ValueError):
            validate_public_http_url(unsafe)


def test_document_parser_validation_and_extraction() -> None:
    # Valid TXT
    txt_doc = parse_uploaded_document(
        filename="terms.txt",
        content_type="text/plain",
        raw_bytes=b"Processing fee 2%. Grievance officer: dpo@example.com",
    )
    assert txt_doc.file_type == "txt"
    assert "Grievance officer" in txt_doc.extracted_text

    # Unsupported extension
    with pytest.raises(AppError) as exc_ext:
        parse_uploaded_document(filename="payload.exe", content_type="application/octet-stream", raw_bytes=b"MZ")
    assert exc_ext.value.status_code == 415

    # Spoofed PDF without %PDF- magic bytes
    with pytest.raises(AppError) as exc_sig:
        parse_uploaded_document(filename="fake.pdf", content_type="application/pdf", raw_bytes=b"NOT_A_PDF")
    assert exc_sig.value.status_code == 400

    # Oversized (> 5 MB)
    with pytest.raises(AppError) as exc_big:
        parse_uploaded_document(
            filename="big.txt",
            content_type="text/plain",
            raw_bytes=b"a" * (5 * 1024 * 1024 + 10),
        )
    assert exc_big.value.status_code == 413

    # Binary null-byte TXT rejected
    with pytest.raises(AppError) as exc_bin:
        parse_uploaded_document(filename="bin.txt", content_type="text/plain", raw_bytes=b"abc\x00def")
    assert exc_bin.value.status_code == 400


@pytest.mark.asyncio
async def test_loan_risk_agent_handles_partial_and_failed_agents(db_session: Session) -> None:
    from app.agents.base import AgentResult

    ctx = LoanAgentContext(
        analysis_id=uuid4(),
        user_id=uuid4(),
        db=db_session,
        app_name="PartialLoanApp",
        permissions=["READ_CONTACTS"],
    )
    perm_res = await PermissionAnalysisAgent().run(ctx)
    failed_lender = AgentResult(
        agent_name="LendingPartnerVerificationAgent",
        stage="specialist_lender",
        status="failed",
        risk_contribution=0.0,
        confidence=0.0,
        data_source="agent_error",
        limitations=["LendingPartnerVerificationAgent failed."],
    )
    synth = await LoanRiskAssessmentAgent().synthesize(ctx, [perm_res, failed_lender])
    assert synth.status == "completed"
    assert synth.output_payload["overall_score"] > 0.0
    assert any("did not complete" in lim for lim in synth.limitations)


def test_loan_analyze_validation_and_partial_input(client: TestClient) -> None:
    headers = _register_headers(client, "loanval@example.com")

    # Partial input (only app_name) succeeds and discloses missing information
    partial = client.post(
        "/api/v1/loans/analyze",
        headers=headers,
        json={"app_name": "MinimalLoanApp"},
    )
    assert partial.status_code == 201, partial.text
    body = partial.json()
    assert body["module"] == "loan_security"
    assert len(body["agent_runs"]) == 6  # Orchestrator + 4 specialists + LoanRiskAssessmentAgent
    missing = body["risk_report"]["provenance_summary"]["missing_information"]
    assert len(missing) >= 3

    # Invalid URL scheme rejected (422)
    bad_url = client.post(
        "/api/v1/loans/analyze",
        headers=headers,
        json={"app_name": "BadUrlApp", "website_url": "javascript:alert(1)"},
    )
    assert bad_url.status_code == 422
