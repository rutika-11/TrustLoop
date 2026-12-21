"""Tests for NetworkX Fraud Graph and Shared Intelligence endpoints."""

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Network Tester", "email": email, "password": "Password123"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['tokens']['access_token']}"}


def test_network_graph_and_unverified_community_report(client: TestClient) -> None:
    headers = _auth_headers(client, "net@example.com")

    # Submit 2 analyses sharing an uncommon PSP to generate both direct and inferred edges
    for idx, receiver in enumerate(
        ("helpdesk1@custompsp", "helpdesk2@custompsp"), start=1
    ):
        resp = client.post(
            "/api/v1/fraud/analyze",
            headers=headers,
            json={
                "amount": 12000 * idx,
                "currency": "INR",
                "channel": "upi",
                "transaction_time": "2026-12-21T15:00:00Z",
                "frequency_24h": 2,
                "sender_identifier": "buyer@okaxis",
                "sender_type": "upi_id",
                "receiver_identifier": receiver,
                "receiver_type": "upi_id",
                "description": "Order payment",
            },
        )
        assert resp.status_code == 201

    graph_resp = client.get("/api/v1/network/graph", headers=headers)
    assert graph_resp.status_code == 200
    graph = graph_resp.json()
    assert graph["stats"]["node_count"] >= 3
    assert graph["stats"]["direct_edges"] >= 2
    assert graph["stats"]["inferred_edges"] >= 1
    assert all("x" in n and "y" in n for n in graph["nodes"])

    # Submit community report and confirm it stays strictly unverified
    report_resp = client.post(
        "/api/v1/intelligence/reports",
        headers=headers,
        json={
            "identifier": "helpdesk1@custompsp",
            "entity_type": "upi_id",
            "category": "upi_scam",
            "description": "User asked for advance verification fee before refund.",
            "evidence_summary": "Screenshot of chat request.",
        },
    )
    assert report_resp.status_code == 201, report_resp.text
    rep = report_resp.json()
    assert rep["moderation_status"] == "unverified"

    # Inspect entity detail
    detail_resp = client.get(f"/api/v1/network/entity/{rep['entity_id']}", headers=headers)
    assert detail_resp.status_code == 200
    entity = detail_resp.json()["entity"]
    assert entity["unverified_report_count"] == 1
    assert entity["corroborated_report_count"] == 0
    assert entity["verification_status"] == "unverified"
