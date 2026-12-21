"""Tests for Phase 3 Document Upload, Unified History, Reports, Ownership, and PDF Export."""

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Report User", "email": email, "password": "Password123"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['tokens']['access_token']}"}


def test_document_upload_unified_history_ownership_and_pdf_export(client: TestClient) -> None:
    headers_a = _auth_headers(client, "owner_a@example.com")
    headers_b = _auth_headers(client, "other_b@example.com")

    # 1. Run a Financial Fraud analysis
    fraud_resp = client.post(
        "/api/v1/fraud/analyze",
        headers=headers_a,
        json={
            "amount": 5000,
            "currency": "INR",
            "channel": "upi",
            "transaction_time": "2026-12-21T12:00:00Z",
            "frequency_24h": 1,
            "sender_identifier": "a@okaxis",
            "sender_type": "upi_id",
            "receiver_identifier": "shop@okicici",
            "receiver_type": "upi_id",
        },
    )
    assert fraud_resp.status_code == 201

    # 2. Run a Loan App Security analysis with uploaded TXT document
    doc_resp = client.post(
        "/api/v1/loans/analyze-document",
        headers=headers_a,
        data={
            "app_name": "DocLoanApp",
            "claimed_lender": "Unlisted Lender",
            "permissions_json": '["READ_CONTACTS", "READ_SMS"]',
            "stated_interest_rate": "36",
            "processing_fee_pct": "12",
            "tenure_days": "14",
        },
        files={
            "file": (
                "agreement.txt",
                b"Security deposit required before disbursal. We collect contacts and sell your data indefinitely.",
                "text/plain",
            )
        },
    )
    assert doc_resp.status_code == 201, doc_resp.text
    loan_data = doc_resp.json()
    loan_id = loan_data["id"]
    assert loan_data["loan_app"]["documents"][0]["filename"] == "agreement.txt"
    assert loan_data["risk_level"] in ("high", "critical")

    # 3. Unified history & filtering
    all_hist = client.get("/api/v1/analyses", headers=headers_a)
    assert all_hist.status_code == 200
    assert len(all_hist.json()) == 2

    loan_only = client.get("/api/v1/analyses?module=loan_security", headers=headers_a)
    assert loan_only.status_code == 200
    assert len(loan_only.json()) == 1
    assert loan_only.json()[0]["id"] == loan_id

    # 4. Reports list & detail
    rep_list = client.get("/api/v1/reports", headers=headers_a)
    assert rep_list.status_code == 200
    assert len(rep_list.json()) == 2

    rep_detail = client.get(f"/api/v1/reports/{loan_id}", headers=headers_a)
    assert rep_detail.status_code == 200
    assert rep_detail.json()["loan_app"]["app_name"] == "DocLoanApp"

    # 5. PDF export
    pdf_resp = client.get(f"/api/v1/reports/{loan_id}/export?format=pdf", headers=headers_a)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")

    # 6. Unified dashboard returns real module & risk distribution counts
    dash = client.get("/api/v1/users/me/dashboard", headers=headers_a)
    assert dash.status_code == 200
    d_body = dash.json()
    assert d_body["total_analyses"] == 2
    assert d_body["financial_fraud_analyses"] == 1
    assert d_body["loan_security_analyses"] == 1
    assert sum(d_body["risk_distribution"].values()) == 2

    # 7. Cross-user ownership enforcement across loans, analyses, reports, and PDF export
    assert client.get(f"/api/v1/loans/analyses/{loan_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/analyses/{loan_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/reports/{loan_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/reports/{loan_id}/export?format=pdf", headers=headers_b).status_code == 404
