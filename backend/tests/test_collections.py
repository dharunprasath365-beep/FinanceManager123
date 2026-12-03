"""Collection + immutable transaction ledger tests."""

from fastapi.testclient import TestClient

CUSTOMER = {
    "full_name": "Collection Customer",
    "phone": "9876501234",
    "address": "1, Street",
    "city": "Chennai",
    "state": "Tamil Nadu",
    "pin_code": "600001",
}


def setup_loan(
    client: TestClient,
    headers: dict[str, str],
    *,
    allocation_policy="oldest_first",
    duration_weeks=4,
    principal="1000.00",
):
    cust = client.post("/api/v1/customers", json=CUSTOMER, headers=headers).json()["id"]
    scheme = client.post(
        "/api/v1/loan-schemes",
        json={
            "name": "Weekly",
            "interest_method": "flat",
            "weekly_interest_rate": "1.0",
            "duration_weeks": duration_weeks,
            "allocation_policy": allocation_policy,
        },
        headers=headers,
    ).json()
    loan = client.post(
        "/api/v1/loans",
        json={
            "customer_id": cust,
            "scheme_id": scheme["id"],
            "principal_amount": principal,
            "disbursement_date": "2026-01-05",
        },
        headers=headers,
    ).json()
    return cust, scheme, loan


def sched(client, headers, loan_id):
    return client.get(f"/api/v1/loans/{loan_id}/schedule", headers=headers).json()["installments"]


def test_partial_payment_updates_installment_and_loan(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    cust, scheme, loan = setup_loan(client, auth_headers)  # 1000 @1% 4wk => payable 1040, 4x260
    first_due = sched(client, auth_headers, loan["id"])[0]["due_date"]
    assert first_due == "2026-01-12"

    r = client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "100.00", "payment_date": first_due},
        headers=auth_headers,
    )
    assert r.status_code == 201, r.text
    txn = r.json()
    assert (
        txn["type"] == "payment"
        and txn["amount"] == "100.00"
        and txn["transaction_id"].startswith("TXN-")
    )

    insts = sched(client, auth_headers, loan["id"])
    assert (
        insts[0]["paid_amount"] == "100.00"
        and insts[0]["outstanding_amount"] == "160.00"
        and insts[0]["status"] == "partial"
    )

    loan_now = client.get(f"/api/v1/loans/{loan['id']}", headers=auth_headers).json()
    assert (
        loan_now["amount_paid"] == "100.00"
        and loan_now["outstanding_amount"] == "940.00"
        and loan_now["status"] == "active"
    )


def test_full_repayment_closes_loan(client: TestClient, auth_headers: dict[str, str]) -> None:
    cust, scheme, loan = setup_loan(client, auth_headers)
    # pay everything at once on first due date (oldest_first across all pending)
    r = client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "1040.00", "payment_date": "2026-01-12"},
        headers=auth_headers,
    )
    assert r.status_code == 201
    loan_now = client.get(f"/api/v1/loans/{loan['id']}", headers=auth_headers).json()
    assert loan_now["outstanding_amount"] == "0.00" and loan_now["status"] == "closed"
    assert all(i["status"] == "paid" for i in sched(client, auth_headers, loan["id"]))


def test_late_payment_no_late_fee_and_still_applies(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    cust, scheme, loan = setup_loan(client, auth_headers)
    # pay well after due date
    r = client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "260.00", "payment_date": "2026-03-01"},
        headers=auth_headers,
    )
    assert r.status_code == 201
    insts = sched(client, auth_headers, loan["id"])
    assert insts[0]["outstanding_amount"] == "0.00"
    # no late fee added; total payable unchanged
    assert (
        client.get(f"/api/v1/loans/{loan['id']}", headers=auth_headers).json()["total_payable"]
        == "1040.00"
    )
    # overdue reporting finds remaining past-due unpaid
    od = client.get(
        f"/api/v1/loans/{loan['id']}/overdue", params={"as_of": "2026-03-01"}, headers=auth_headers
    ).json()
    assert all(o["due_date"] < "2026-03-01" for o in od)


def test_advance_payment_recorded_separately_not_as_repayment(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    cust, scheme, loan = setup_loan(client, auth_headers)  # payable 1040
    r = client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "1500.00", "payment_date": "2026-01-12"},
        headers=auth_headers,
    )
    assert r.status_code == 201
    loan_now = client.get(f"/api/v1/loans/{loan['id']}", headers=auth_headers).json()
    assert loan_now["outstanding_amount"] == "0.00"
    assert loan_now["amount_paid"] == "1040.00"  # advance NOT counted as repayment
    assert loan_now["advance_balance"] == "460.00"


def test_standalone_advance_then_apply_to_upcoming(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    cust, scheme, loan = setup_loan(client, auth_headers)  # 4x260, first due 2026-01-12
    # record advance before any installment is due
    adv = client.post(
        f"/api/v1/loans/{loan['id']}/advance",
        json={"amount": "260.00", "payment_date": "2026-01-06"},
        headers=auth_headers,
    )
    assert adv.status_code == 201
    loan_now = client.get(f"/api/v1/loans/{loan['id']}", headers=auth_headers).json()
    assert (
        loan_now["advance_balance"] == "260.00" and loan_now["amount_paid"] == "0.00"
    )  # not counted as repayment
    # apply advance to upcoming installment #1
    applied = client.post(
        f"/api/v1/loans/{loan['id']}/apply-advance",
        json={"payment_date": "2026-01-11"},
        headers=auth_headers,
    )
    assert applied.status_code == 200, applied.text
    insts = sched(client, auth_headers, loan["id"])
    assert insts[0]["status"] == "paid" and insts[0]["outstanding_amount"] == "0.00"
    loan_now = client.get(f"/api/v1/loans/{loan['id']}", headers=auth_headers).json()
    assert loan_now["advance_balance"] == "0.00" and loan_now["amount_paid"] == "260.00"


def test_manual_policy(client: TestClient, auth_headers: dict[str, str]) -> None:
    cust, scheme, loan = setup_loan(client, auth_headers, allocation_policy="manual")
    insts = sched(client, auth_headers, loan["id"])
    target = insts[2]["id"]
    r = client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={
            "amount": "260.00",
            "payment_date": "2026-01-12",
            "allocations": [{"installment_id": target, "amount": "260.00"}],
        },
        headers=auth_headers,
    )
    assert r.status_code == 201, r.text
    insts = sched(client, auth_headers, loan["id"])
    assert (
        insts[2]["status"] == "paid" and insts[0]["status"] == "pending"
    )  # manual targets chosen installment
    # manual requires explicit allocations
    bad = client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "10.00", "payment_date": "2026-01-12"},
        headers=auth_headers,
    )
    assert bad.status_code == 422


def test_transactions_are_immutable_append_only_and_ledger(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    cust, scheme, loan = setup_loan(client, auth_headers)
    client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "50.00", "payment_date": "2026-01-12"},
        headers=auth_headers,
    )
    client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "60.00", "payment_date": "2026-01-19"},
        headers=auth_headers,
    )

    ledger = client.get(f"/api/v1/loans/{loan['id']}/ledger", headers=auth_headers).json()
    assert ledger["total"] == 2 and len(ledger["items"]) == 2
    assert ledger["amount_paid"] == "110.00"
    assert ledger["total_collected"] == "110.00"
    txn_id = ledger["items"][0]["transaction_id"]
    assert txn_id.startswith("TXN-")
    # no PATCH/PUT/DELETE on transactions
    for method in ("patch", "put", "delete"):
        resp = getattr(client, method)(f"/api/v1/transactions/{txn_id}", headers=auth_headers)
        assert resp.status_code in (404, 405)
    # customer ledger aggregates across loans
    cledger = client.get(f"/api/v1/customers/{cust}/ledger", headers=auth_headers).json()
    assert cledger["total_collected"] == "110.00"


def test_invalid_amount_and_closed_loan(client: TestClient, auth_headers: dict[str, str]) -> None:
    cust, scheme, loan = setup_loan(client, auth_headers)
    bad = client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "0", "payment_date": "2026-01-12"},
        headers=auth_headers,
    )
    assert bad.status_code == 422
    neg = client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "-5", "payment_date": "2026-01-12"},
        headers=auth_headers,
    )
    assert neg.status_code == 422
    # close loan then attempt collection
    client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "1040.00", "payment_date": "2026-01-12"},
        headers=auth_headers,
    )
    closed = client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "10", "payment_date": "2026-01-19"},
        headers=auth_headers,
    )
    assert closed.status_code == 422
