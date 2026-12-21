"""Authentication, JWT, refresh rotation, and profile endpoint tests."""

from fastapi.testclient import TestClient


def test_register_login_me_refresh_logout_flow(client: TestClient) -> None:
    # 1. Register
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Aarav Mehta",
            "email": "Aarav@Example.com",
            "password": "Password123",
        },
    )
    assert reg.status_code == 201, reg.text
    reg_body = reg.json()
    assert reg_body["user"]["email"] == "aarav@example.com"
    assert reg_body["user"]["role"] == "user"
    assert "password_hash" not in reg_body["user"]
    access_token = reg_body["tokens"]["access_token"]
    refresh_token = reg_body["tokens"]["refresh_token"]

    # 2. Duplicate registration rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Duplicate User",
            "email": "aarav@example.com",
            "password": "Password123",
        },
    )
    assert dup.status_code == 409

    # 3. Authenticated /users/me
    me = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me.status_code == 200
    assert me.json()["full_name"] == "Aarav Mehta"

    # 4. Update profile
    patch = client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"full_name": "Aarav K. Mehta"},
    )
    assert patch.status_code == 200
    assert patch.json()["full_name"] == "Aarav K. Mehta"

    # 5. Wrong password rejected
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "aarav@example.com", "password": "WrongPassword9"},
    )
    assert bad_login.status_code == 401

    # 6. Refresh rotates token and revokes old one
    refreshed = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refreshed.status_code == 200
    new_refresh = refreshed.json()["refresh_token"]
    assert new_refresh != refresh_token

    reused = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert reused.status_code == 401

    # 7. Logout revokes new refresh token
    logout = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_refresh},
    )
    assert logout.status_code == 200

    after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_refresh},
    )
    assert after_logout.status_code == 401


def test_me_requires_valid_bearer_token(client: TestClient) -> None:
    missing = client.get("/api/v1/users/me")
    assert missing.status_code == 401

    invalid = client.get(
        "/api/v1/users/me",
        headers={"Authorization": "Bearer not-a-real-jwt"},
    )
    assert invalid.status_code == 401


def test_weak_password_rejected(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test User",
            "email": "weak@example.com",
            "password": "passwordonly",
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"
