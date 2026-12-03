"""Stage 8: one full end-to-end business flow through the real API."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.services.auth_service import login_limiter

PASSWORD = "Stage2-Strong-Password-42"


def test_full_admin_workflow(client: TestClient, admin, session: Session) -> None:
    """bootstrap -> login -> customer/group/scheme/loan -> collect -> adjust/reverse
    -> reports/exports -> dashboard -> change password -> logout."""
    login_limiter.clear()

    # 1. login (admin fixture bootstrapped)
    r = client.post("/api/v1/auth/login", json={"username": "admin", "password": PASSWORD})
    assert r.status_code == 200, r.text
    h = {"X-CSRF-Token": r.json()["csrf_token"]}
    assert client.get("/api/v1/auth/me").status_code == 200

    # 2. customer
    cust = client.post(
        "/api/v1/customers",
        json={
            "full_name": "E2E Customer",
            "phone": "9876509999",
            "address": "1, Street",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "pin_code": "600001",
        },
        headers=h,
    ).json()
    assert cust["customer_id"].startswith("CUS-")

    # 3. group + membership
    group = client.post(
        "/api/v1/groups", json={"name": "E2E Group", "created_date": "2026-01-01"}, headers=h
    ).json()
    added = client.post(
        f"/api/v1/groups/{group['id']}/members", json={"customer_id": cust["id"]}, headers=h
    )
    assert added.status_code == 201

    # 4. loan scheme + loan tied to group
    scheme = client.post(
        "/api/v1/loan-schemes",
        json={
            "name": "E2E Weekly",
            "interest_method": "flat",
            "weekly_interest_rate": "1.0",
            "duration_weeks": 4,
            "allocation_policy": "oldest_first",
        },
        headers=h,
    ).json()
    loan = client.post(
        "/api/v1/loans",
        json={
            "customer_id": cust["id"],
            "scheme_id": scheme["id"],
            "group_id": group["id"],
            "principal_amount": "1000.00",
            "disbursement_date": "2026-01-05",
        },
        headers=h,
    ).json()
    assert loan["total_payable"] == "1040.00"
    sched = client.get(f"/api/v1/loans/{loan['id']}/schedule", headers=h).json()["installments"]
    assert len(sched) == 4

    # 5. partial + late collection
    col = client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "300.00", "payment_date": "2026-02-01", "notes": "e2e partial"},
        headers=h,
    )
    assert col.status_code == 201, col.text
    assert col.json()["transaction_id"].startswith("TXN-")
    loan_now = client.get(f"/api/v1/loans/{loan['id']}", headers=h).json()
    assert loan_now["amount_paid"] == "300.00" and loan_now["outstanding_amount"] == "740.00"

    # 6. ledger + customer/group population
    ledger = client.get(f"/api/v1/loans/{loan['id']}/ledger", headers=h).json()
    assert ledger["total_collected"] == "300.00" and ledger["amount_paid"] == "300.00"
    csummary = client.get(f"/api/v1/customers/{cust['id']}/summary", headers=h).json()
    assert csummary["active_loan_count"] == 1 and csummary["outstanding_amount"] == "740.00"
    gsummary = client.get(f"/api/v1/groups/{group['id']}/summary", headers=h).json()
    assert gsummary["active_loan_count"] == 1 and gsummary["outstanding_amount"] == "740.00"

    # 7. immutable adjustment (waiver) then reversal of the payment
    adj = client.post(
        f"/api/v1/loans/{loan['id']}/adjustment",
        json={
            "items": [{"installment_id": sched[1]["id"], "amount": "10.00"}],
            "effective_date": "2026-02-02",
            "notes": "e2e waiver",
        },
        headers=h,
    )
    assert adj.status_code == 201, adj.text
    assert adj.json()["type"] == "adjustment"
    rev = client.post(
        f"/api/v1/transactions/{col.json()['transaction_id']}/reverse",
        json={"effective_date": "2026-02-03", "notes": "e2e reversal"},
        headers=h,
    )
    assert rev.status_code == 201, rev.text
    assert rev.json()["type"] == "reversal"
    after = client.get(f"/api/v1/loans/{loan['id']}", headers=h).json()
    assert after["amount_paid"] == "0.00"  # payment fully reversed
    assert after["outstanding_amount"] == "1030.00"  # 1040 - 10 waiver

    # 8. persisted overdue
    refreshed = client.post("/api/v1/admin/refresh-overdue?as_of=2026-03-01", headers=h)
    assert refreshed.status_code == 200 and refreshed.json()["updated"] >= 1

    # 9. reports + real exports
    portfolio = client.get("/api/v1/reports/loan-portfolio", headers=h).json()
    assert portfolio["total"] == 1
    pdf = client.get("/api/v1/reports/loan-portfolio?format=pdf", headers=h)
    assert pdf.content[:4] == b"%PDF"
    xlsx = client.get("/api/v1/reports/loan-portfolio?format=excel", headers=h)
    assert xlsx.content[:2] == b"PK"

    # 10. dashboard real figures (money as strings)
    d = client.get("/api/v1/dashboard?as_of=2026-03-01", headers=h).json()
    assert d["customers"]["total"] == 1 and d["loans"]["active"] == 1
    assert d["loans"]["total_payable"] == "1040.00"
    assert d["loans"]["outstanding"] == "1030.00"
    assert d["collections"]["payment_count"] == 1  # reversal not a payment

    # 11. audit trail contains the key actions
    actions = {row.action for row in session.scalars(select(AuditLog)).all()}
    for action in (
        "admin.login_succeeded",
        "customer.created",
        "group.created",
        "loan.created",
        "collection.recorded",
        "adjustment.recorded",
        "transaction.reversed",
        "overdue.refreshed",
    ):
        assert action in actions, action

    # 12. password change + logout
    client.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "Stage2-E2E-New-Pass-99"},
        headers=h,
    )
    assert (
        client.post(
            "/api/v1/auth/login", json={"username": "admin", "password": PASSWORD}
        ).status_code
        == 401
    )
    login_limiter.clear()
    relogin = client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "Stage2-E2E-New-Pass-99"}
    )
    assert relogin.status_code == 200
    h2 = {"X-CSRF-Token": relogin.json()["csrf_token"]}
    assert client.post("/api/v1/auth/logout", headers=h2).status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_empty_database_has_no_fabricated_figures(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    d = client.get("/api/v1/dashboard?as_of=2026-01-01", headers=auth_headers).json()
    assert d["customers"]["total"] == 0 and d["loans"]["active"] == 0
    assert d["loans"]["outstanding"] == "0.00" and d["collections"]["total_collected"] == "0.00"
    assert client.get("/api/v1/reports/loan-portfolio", headers=auth_headers).json()["total"] == 0
