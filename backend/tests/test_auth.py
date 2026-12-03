"""Authentication, CSRF, session and password-change tests."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_token
from app.models.admin import Admin, AdminSession
from app.models.audit_log import AuditLog
from app.services.auth_service import login_limiter

PASSWORD = "Stage2-Strong-Password-42"
NEW_PASSWORD = "Stage2-New-Strong-Password-99"


@pytest.fixture(autouse=True)
def clear_login_limiter():
    login_limiter.clear()
    yield
    login_limiter.clear()


def login(client: TestClient, username="admin", password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"username": username, "password": password})


def test_login_returns_admin_and_sets_cookies(client: TestClient, admin) -> None:
    response = login(client)

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["admin"]["username"] == "admin"
    assert payload["csrf_token"]
    assert "httponly" in response.headers.get("set-cookie", "").lower()
    assert client.cookies.get("fm_session")


def test_me_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_returns_current_admin(client: TestClient, admin) -> None:
    assert login(client).status_code == 200
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 200
    assert response.json()["username"] == "admin"


def test_wrong_password_is_audited(client: TestClient, admin, session: Session) -> None:
    response = login(client, password="wrong-password")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"
    refreshed = session.scalar(select(Admin).where(Admin.username == "admin"))
    assert refreshed.failed_login_attempts == 1
    assert session.scalars(select(AuditLog)).all()[0].action == "admin.login_failed"


def test_login_is_rate_limited(client: TestClient, admin) -> None:
    for _ in range(5):
        assert login(client, password="wrong").status_code == 401
    response = login(client)
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "rate_limited"


def test_logout_requires_csrf_then_invalidates_session(client: TestClient, admin) -> None:
    csrf = login(client).json()["csrf_token"]

    assert client.post("/api/v1/auth/logout").status_code == 403
    response = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_password_change_revokes_other_sessions(
    client: TestClient, admin, session: Session
) -> None:
    from app.services.auth_service import authenticate

    csrf = login(client).json()["csrf_token"]
    # A second active session (e.g. another device) must be revoked as well.
    second = authenticate(
        session,
        username="admin",
        password=PASSWORD,
        ip_address="192.0.2.55",
        user_agent="test-device",
    )
    second_session_id = session.scalar(
        select(AdminSession.id).where(AdminSession.token_hash == hash_token(second.session_token))
    )

    response = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 204

    assert login(client, password=PASSWORD).status_code == 401
    login_limiter.clear()
    assert login(client, password=NEW_PASSWORD).status_code == 200
    second_row = session.get(AdminSession, second_session_id)
    assert second_row.revoked_at is not None


def test_rejects_weak_new_password(client: TestClient, admin) -> None:
    csrf = login(client).json()["csrf_token"]
    response = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "short"},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 422
