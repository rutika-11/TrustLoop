"""Health and configuration transparency endpoint tests."""

from fastapi.testclient import TestClient


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "TrustLoop API"
    assert body["health"] == "/api/v1/health"


def test_health_endpoint_reports_ai_and_db_modes(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["ai_mode"] == "deterministic_fallback"
    assert body["database_configured"] is False
    assert "timestamp" in body


def test_health_db_reports_unconfigured_honestly(client: TestClient) -> None:
    response = client.get("/api/v1/health/db")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unconfigured"
    assert body["dialect"] == "postgresql"
