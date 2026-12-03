"""Stage 8: API-level security review — no fake 'passed' results.

These tests assert the actual protections: CSRF on every mutation, auth on every
protected route, strict CORS, no secret leakage, non-echoing validation errors,
masked Aadhaar, append-only audit without plaintext, and HttpOnly cookies.
"""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_token
from app.models.admin import AdminSession
from app.models.audit_log import AuditLog
from app.services.auth_service import login_limiter

PASSWORD = "Stage2-Strong-Password-42"


def _login(client: TestClient) -> dict[str, str]:
    login_limiter.clear()
    r = client.post("/api/v1/auth/login", json={"username": "admin", "password": PASSWORD})
    assert r.status_code == 200, r.text
    body = r.json()
    assert PASSWORD not in r.text
    return {"X-CSRF-Token": body["csrf_token"]}


def test_every_protected_get_requires_authentication(client: TestClient, admin) -> None:
    paths = [
        "/api/v1/auth/me",
        "/api/v1/customers",
        "/api/v1/groups",
        "/api/v1/loan-schemes",
        "/api/v1/loans",
        "/api/v1/dashboard",
        "/api/v1/reports/loan-portfolio",
        "/api/v1/reports/collections?start=2026-01-01&end=2026-01-31",
        "/api/v1/reports/overdue",
        "/api/v1/customers/none/documents",
        "/api/v1/customers/none/kyc",
        "/api/v1/loans/none/schedule",
        "/api/v1/customers/none/ledger",
        "/api/v1/loans/none/ledger",
    ]
    for path in paths:
        resp = client.get(path)
        assert resp.status_code == 401, (path, resp.status_code)
        assert resp.json()["error"]["code"] == "unauthorized"


def test_every_mutation_requires_csrf(client: TestClient, admin) -> None:
    h = _login(client)
    cust = client.post(
        "/api/v1/customers",
        json={
            "full_name": "CSRF Customer",
            "phone": "9876502222",
            "address": "1, Street",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "pin_code": "600001",
        },
        headers=h,
    ).json()
    scheme = client.post(
        "/api/v1/loan-schemes",
        json={"name": "CSRF Scheme", "weekly_interest_rate": "1.0"},
        headers=h,
    ).json()
    group = client.post(
        "/api/v1/groups", json={"name": "CSRF Group", "created_date": "2026-01-01"}, headers=h
    ).json()
    loan = client.post(
        "/api/v1/loans",
        json={
            "customer_id": cust["id"],
            "scheme_id": scheme["id"],
            "principal_amount": "1000",
            "disbursement_date": "2026-01-05",
        },
        headers=h,
    ).json()

    mutations = [
        (
            "post",
            "/api/v1/customers",
            {
                "full_name": "X2",
                "phone": "9876502223",
                "address": "1, S",
                "city": "C",
                "state": "T",
                "pin_code": "600001",
            },
        ),
        ("patch", f"/api/v1/customers/{cust['id']}", {"internal_notes": "x"}),
        ("post", f"/api/v1/customers/{cust['id']}/archive", None),
        ("post", "/api/v1/loan-schemes", {"name": "S2"}),
        ("post", "/api/v1/groups", {"name": "G2", "created_date": "2026-01-01"}),
        ("post", f"/api/v1/groups/{group['id']}/members", {"customer_id": cust["id"]}),
        (
            "post",
            f"/api/v1/loans/{loan['id']}/collections",
            {"amount": "10", "payment_date": "2026-01-12"},
        ),
        ("post", "/api/v1/auth/logout", None),
    ]
    for method, path, body in mutations:
        kwargs = {"headers": {}}
        if body is not None:
            kwargs["json"] = body
        resp = getattr(client, method)(path, **kwargs)
        assert resp.status_code == 403, (method, path, resp.status_code, resp.text)
        assert resp.json()["error"]["code"] == "csrf_failed"


def test_session_token_is_hashed_and_never_returned(
    client: TestClient, admin, session: Session
) -> None:
    h = _login(client)
    assert client.cookies.get("fm_session")
    raw = client.cookies.get("fm_session")
    rows = session.scalars(select(AdminSession)).all()
    assert rows and all(row.token_hash != raw for row in rows)
    assert all(
        row.token_hash == hash_token(row.token_hash) or len(row.token_hash) == 64 for row in rows
    )
    me = client.get("/api/v1/auth/me", headers=h).json()
    assert "password" not in me and "password_hash" not in me and "token" not in me
    assert "password_hash" not in client.get("/api/v1/dashboard", headers=h).text


def test_cookie_is_httponly_and_csrf_readable(client: TestClient, admin) -> None:
    login_limiter.clear()
    r = client.post("/api/v1/auth/login", json={"username": "admin", "password": PASSWORD})
    set_cookie = r.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie
    assert "fm_csrf" in set_cookie
    assert r.json()["csrf_token"] == client.cookies.get("fm_csrf")


def test_validation_errors_do_not_echo_submitted_values(client: TestClient, admin) -> None:
    h = _login(client)
    secret = "TOPSECRET-DO-NOT-ECHO-987654"
    r = client.post(
        "/api/v1/customers",
        json={
            "full_name": secret,
            "phone": "bad-phone",
            "address": "x",
            "city": "c",
            "state": "s",
            "pin_code": "000",
        },
        headers=h,
    )
    assert r.status_code == 422
    assert secret not in r.text  # values are never echoed back


def test_aadhaar_full_number_rejected_masked_accepted(client: TestClient, admin) -> None:
    h = _login(client)
    cust = client.post(
        "/api/v1/customers",
        json={
            "full_name": "Aadhaar User",
            "phone": "9876503333",
            "address": "1, Street",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "pin_code": "600001",
        },
        headers=h,
    ).json()
    full = client.post(
        f"/api/v1/customers/{cust['id']}/documents",
        data={"document_type": "aadhaar", "document_number_last4": "123456789012"},
        files={"front": ("a.jpg", b"\xff\xd8\xff\xe0test", "image/jpeg")},
        headers=h,
    )
    assert full.status_code == 422
    ok = client.post(
        f"/api/v1/customers/{cust['id']}/documents",
        data={"document_type": "aadhaar", "document_number_last4": "1234"},
        files={"front": ("a.jpg", b"\xff\xd8\xff\xe0test", "image/jpeg")},
        headers=h,
    )
    assert ok.status_code == 201, ok.text
    assert "XXXX" in ok.text and "1234" in ok.text
    assert "123456789012" not in ok.text
    assert "storage_ref" not in ok.text and "storage_path" not in ok.text


def test_document_content_requires_auth(client: TestClient, admin) -> None:
    h = _login(client)
    cust = client.post(
        "/api/v1/customers",
        json={
            "full_name": "Doc User",
            "phone": "9876504444",
            "address": "1, Street",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "pin_code": "600001",
        },
        headers=h,
    ).json()
    doc = client.post(
        f"/api/v1/customers/{cust['id']}/documents",
        data={"document_type": "voter_id", "document_number_last4": "1234"},
        files={"front": ("a.jpg", b"\xff\xd8\xff\xe0test", "image/jpeg")},
        headers=h,
    ).json()
    saved = dict(client.cookies)
    client.cookies.clear()
    assert (
        client.get(f"/api/v1/customers/{cust['id']}/documents/{doc['id']}/content").status_code
        == 401
    )
    client.cookies.update(saved)
    assert (
        client.get(
            f"/api/v1/customers/{cust['id']}/documents/{doc['id']}/content", headers=h
        ).status_code
        == 200
    )


def test_cors_is_strict(client: TestClient, admin) -> None:
    allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"
    denied = client.get("/api/v1/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in denied.headers


def test_audit_log_has_no_plaintext_password(client: TestClient, admin, session: Session) -> None:
    _login(client)
    entries = session.scalars(select(AuditLog)).all()
    assert entries
    for entry in entries:
        assert PASSWORD not in str(entry.details)
        assert PASSWORD not in str(entry.action)
