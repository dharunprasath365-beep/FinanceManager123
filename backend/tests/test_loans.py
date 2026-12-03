"""Loan scheme + loan origination + schedule persistence tests."""

from decimal import Decimal

from fastapi.testclient import TestClient

CUSTOMER = {
    "full_name": "Loan Customer",
    "phone": "9876501234",
    "address": "1, Street",
    "city": "Chennai",
    "state": "Tamil Nadu",
    "pin_code": "600001",
}


def register(client: TestClient, headers: dict[str, str], **overrides) -> str:
    payload = {**CUSTOMER, **overrides}
    response = client.post("/api/v1/customers", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def create_scheme(client: TestClient, headers: dict[str, str], **overrides):
    payload = {
        "name": "Weekly Micro",
        "interest_method": "flat",
        "weekly_interest_rate": "1.0",
        "duration_weeks": 10,
    }
    payload.update(overrides)
    response = client.post("/api/v1/loan-schemes", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def create_loan(
    client: TestClient, headers: dict[str, str], customer_id: str, scheme_id: str, **overrides
):
    payload = {
        "customer_id": customer_id,
        "scheme_id": scheme_id,
        "principal_amount": "1000.00",
        "disbursement_date": "2026-01-05",
    }
    payload.update(overrides)
    response = client.post("/api/v1/loans", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_scheme_creation_and_sequence(client: TestClient, auth_headers: dict[str, str]) -> None:
    first = create_scheme(client, auth_headers)
    assert first["scheme_id"] == "SCHEME-0001"
    assert first["interest_method"] == "flat"
    assert first["weekly_interest_rate"] == "1.0000"
    assert first["allocation_policy"] == "oldest_first"
    assert first["late_fee_enabled"] is False
    second = create_scheme(client, auth_headers, name="Evening")
    assert second["scheme_id"] == "SCHEME-0002"


def test_scheme_rejects_bad_interest_method(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    r = client.post(
        "/api/v1/loan-schemes",
        json={"name": "X Bad", "interest_method": "compound"},
        headers=auth_headers,
    )
    assert r.status_code == 422


def test_scheme_rejects_inverted_amount_bounds(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    r = client.post(
        "/api/v1/loan-schemes",
        json={"name": "X Bad", "min_amount": "5000", "max_amount": "1000"},
        headers=auth_headers,
    )
    assert r.status_code == 422


def test_flat_loan_creation_and_schedule(client: TestClient, auth_headers: dict[str, str]) -> None:
    customer_id = register(client, auth_headers)
    scheme = create_scheme(client, auth_headers)
    loan = create_loan(client, auth_headers, customer_id, scheme["id"])

    assert loan["loan_id"] == "LOAN-000001"
    # 1000 @ 1%/wk flat, 10 weeks => interest 100, payable 1100, 10 x 110
    assert loan["principal_amount"] == "1000.00"
    assert loan["total_interest"] == "100.00"
    assert loan["total_payable"] == "1100.00"
    assert loan["outstanding_amount"] == "1100.00"
    assert loan["amount_paid"] == "0.00"
    assert loan["amount_paid"].startswith("0")  # string, not number
    assert loan["duration_weeks"] == 10
    assert loan["interest_method"] == "flat"

    sched = client.get(f"/api/v1/loans/{loan['id']}/schedule", headers=auth_headers).json()
    assert len(sched["installments"]) == 10
    assert sched["installments"][0]["installment_number"] == 1
    assert sched["installments"][0]["due_date"] == "2026-01-12"
    assert sched["installments"][-1]["due_date"] == "2026-03-16"
    assert sched["installments"][0]["total_amount"] == "110.00"
    # exact totals
    sum_total = sum(Decimal(x["total_amount"]) for x in sched["installments"])
    assert sum_total == Decimal("1100.00")
    sum_principal = sum(Decimal(x["principal_amount"]) for x in sched["installments"])
    assert sum_principal == Decimal("1000.00")
    sum_interest = sum(Decimal(x["interest_amount"]) for x in sched["installments"])
    assert sum_interest == Decimal("100.00")


def test_reducing_balance_loan(client: TestClient, auth_headers: dict[str, str]) -> None:
    customer_id = register(client, auth_headers)
    scheme = create_scheme(
        client, auth_headers, interest_method="reducing_balance", duration_weeks=3
    )
    loan = create_loan(client, auth_headers, customer_id, scheme["id"], principal_amount="1000.00")
    assert loan["interest_method"] == "reducing_balance"
    assert loan["total_interest"] == "20.00"
    sched = client.get(f"/api/v1/loans/{loan['id']}/schedule", headers=auth_headers).json()
    assert sched["installments"][0]["interest_amount"] == "10.00"
    assert sched["installments"][-1]["interest_amount"] == "3.33"


def test_money_input_accepts_decimal_string_and_rejects_zero(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    customer_id = register(client, auth_headers)
    scheme = create_scheme(client, auth_headers)
    ok = create_loan(client, auth_headers, customer_id, scheme["id"], principal_amount="1234.56")
    assert ok["principal_amount"] == "1234.56"
    bad = client.post(
        "/api/v1/loans",
        json={
            "customer_id": customer_id,
            "scheme_id": scheme["id"],
            "principal_amount": "0",
            "disbursement_date": "2026-01-05",
        },
        headers=auth_headers,
    )
    assert bad.status_code == 422


def test_scheme_amount_bounds_enforced(client: TestClient, auth_headers: dict[str, str]) -> None:
    customer_id = register(client, auth_headers)
    scheme = create_scheme(client, auth_headers, min_amount="1000", max_amount="5000")
    below = client.post(
        "/api/v1/loans",
        json={
            "customer_id": customer_id,
            "scheme_id": scheme["id"],
            "principal_amount": "500",
            "disbursement_date": "2026-01-05",
        },
        headers=auth_headers,
    )
    assert below.status_code == 422
    assert below.json()["error"]["code"] == "amount_below_minimum"
    above = client.post(
        "/api/v1/loans",
        json={
            "customer_id": customer_id,
            "scheme_id": scheme["id"],
            "principal_amount": "6000",
            "disbursement_date": "2026-01-05",
        },
        headers=auth_headers,
    )
    assert above.status_code == 422
    assert above.json()["error"]["code"] == "amount_above_maximum"


def test_inactive_scheme_blocks_origination(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    customer_id = register(client, auth_headers)
    scheme = create_scheme(client, auth_headers)
    client.patch(
        f"/api/v1/loan-schemes/{scheme['id']}", json={"status": "inactive"}, headers=auth_headers
    )
    r = client.post(
        "/api/v1/loans",
        json={
            "customer_id": customer_id,
            "scheme_id": scheme["id"],
            "principal_amount": "1000",
            "disbursement_date": "2026-01-05",
        },
        headers=auth_headers,
    )
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "scheme_inactive"


def test_scheme_terms_are_snapshotted(client: TestClient, auth_headers: dict[str, str]) -> None:
    customer_id = register(client, auth_headers)
    scheme = create_scheme(client, auth_headers, weekly_interest_rate="1.0", duration_weeks=10)
    loan = create_loan(client, auth_headers, customer_id, scheme["id"])
    assert loan["total_payable"] == "1100.00"
    # edit scheme afterwards — existing loan must not change
    client.patch(
        f"/api/v1/loan-schemes/{scheme['id']}",
        json={"weekly_interest_rate": "5.0", "duration_weeks": 4},
        headers=auth_headers,
    )
    refetched = client.get(f"/api/v1/loans/{loan['id']}", headers=auth_headers).json()
    assert refetched["total_payable"] == "1100.00"
    assert refetched["duration_weeks"] == 10
    sched = client.get(f"/api/v1/loans/{loan['id']}/schedule", headers=auth_headers).json()
    assert len(sched["installments"]) == 10


def test_duration_override_per_loan(client: TestClient, auth_headers: dict[str, str]) -> None:
    customer_id = register(client, auth_headers)
    scheme = create_scheme(client, auth_headers, duration_weeks=10)
    loan = create_loan(client, auth_headers, customer_id, scheme["id"], duration_weeks=4)
    assert loan["duration_weeks"] == 4
    # 1000 @1% flat 4wk => interest 40, payable 1040
    assert loan["total_payable"] == "1040.00"
    sched = client.get(f"/api/v1/loans/{loan['id']}/schedule", headers=auth_headers).json()
    assert len(sched["installments"]) == 4


def test_group_membership_required(client: TestClient, auth_headers: dict[str, str]) -> None:
    customer_id = register(client, auth_headers)
    scheme = create_scheme(client, auth_headers)
    # create group
    g = client.post(
        "/api/v1/groups",
        json={"name": "Test Group", "created_date": "2026-01-01"},
        headers=auth_headers,
    ).json()
    # customer not a member
    r = client.post(
        "/api/v1/loans",
        json={
            "customer_id": customer_id,
            "scheme_id": scheme["id"],
            "group_id": g["id"],
            "principal_amount": "1000",
            "disbursement_date": "2026-01-05",
        },
        headers=auth_headers,
    )
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "not_group_member"
    # add member then retry
    client.post(
        f"/api/v1/groups/{g['id']}/members", json={"customer_id": customer_id}, headers=auth_headers
    )
    ok = client.post(
        "/api/v1/loans",
        json={
            "customer_id": customer_id,
            "scheme_id": scheme["id"],
            "group_id": g["id"],
            "principal_amount": "1000",
            "disbursement_date": "2026-01-05",
        },
        headers=auth_headers,
    )
    assert ok.status_code == 201
    assert ok.json()["group_id"] == g["id"]


def test_list_and_filter_loans(client: TestClient, auth_headers: dict[str, str]) -> None:
    customer_id = register(client, auth_headers)
    scheme = create_scheme(client, auth_headers)
    create_loan(client, auth_headers, customer_id, scheme["id"], principal_amount="1000.00")
    listing = client.get("/api/v1/loans", headers=auth_headers).json()
    assert listing["total"] == 1
    filtered = client.get(f"/api/v1/loans?customer_id={customer_id}", headers=auth_headers).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["customer_id"] == customer_id


def test_unknown_customer_and_scheme(client: TestClient, auth_headers: dict[str, str]) -> None:
    scheme = create_scheme(client, auth_headers)
    r1 = client.post(
        "/api/v1/loans",
        json={
            "customer_id": "nope",
            "scheme_id": scheme["id"],
            "principal_amount": "1000",
            "disbursement_date": "2026-01-05",
        },
        headers=auth_headers,
    )
    assert r1.status_code == 404
    customer_id = register(client, auth_headers)
    r2 = client.post(
        "/api/v1/loans",
        json={
            "customer_id": customer_id,
            "scheme_id": "nope",
            "principal_amount": "1000",
            "disbursement_date": "2026-01-05",
        },
        headers=auth_headers,
    )
    assert r2.status_code == 404
