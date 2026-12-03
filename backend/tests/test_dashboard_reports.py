"""Stage 7 dashboard + reports + PDF/XLSX export tests (no fabricated data)."""

from fastapi.testclient import TestClient

CUSTOMER = {
    "full_name": "Report Customer",
    "phone": "9876501234",
    "address": "1, Street",
    "city": "Chennai",
    "state": "Tamil Nadu",
    "pin_code": "600001",
}


def make_loan(client, headers, principal="1000.00", weeks=4, policy="oldest_first"):
    cust = client.post("/api/v1/customers", json=CUSTOMER, headers=headers).json()["id"]
    scheme = client.post(
        "/api/v1/loan-schemes",
        json={
            "name": "Weekly",
            "interest_method": "flat",
            "weekly_interest_rate": "1.0",
            "duration_weeks": weeks,
            "allocation_policy": policy,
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


def test_dashboard_empty_is_zero(client: TestClient, auth_headers: dict[str, str]) -> None:
    d = client.get("/api/v1/dashboard", params={"as_of": "2026-01-01"}, headers=auth_headers).json()
    assert d["customers"]["total"] == 0
    assert d["loans"]["total_payable"] == "0.00"
    assert d["loans"]["outstanding"] == "0.00"
    assert d["collections"]["total_collected"] == "0.00"
    assert d["overdue"]["count"] == 0 and d["overdue"]["amount"] == "0.00"


def test_dashboard_real_figures(client: TestClient, auth_headers: dict[str, str]) -> None:
    cust, scheme, loan = make_loan(client, auth_headers)  # payable 1040
    client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "260.00", "payment_date": "2026-01-12"},
        headers=auth_headers,
    )
    d = client.get("/api/v1/dashboard", params={"as_of": "2026-01-13"}, headers=auth_headers).json()
    assert d["customers"]["total"] == 1 and d["customers"]["active"] == 1
    assert d["schemes"]["total"] == 1
    assert d["loans"]["active"] == 1
    assert d["loans"]["total_principal"] == "1000.00"
    assert d["loans"]["total_interest"] == "40.00"
    assert d["loans"]["total_payable"] == "1040.00"
    assert d["loans"]["amount_paid"] == "260.00"
    assert d["loans"]["outstanding"] == "780.00"
    assert (
        d["collections"]["total_collected"] == "260.00" and d["collections"]["payment_count"] == 1
    )
    # overdue as_of after first due; #1 paid; as_of 2026-01-13 only #1 due 2026-01-12 paid
    assert d["overdue"]["amount"] == "0.00"


def test_overdue_detection(client: TestClient, auth_headers: dict[str, str]) -> None:
    cust, scheme, loan = make_loan(client, auth_headers)
    d = client.get("/api/v1/dashboard", params={"as_of": "2026-02-01"}, headers=auth_headers).json()
    # due 2026-01-12/19/26 unpaid; last due 2026-02-02; as_of 2026-02-01 -> 3 past-due x260
    # as_of 2026-02-01: three past-due unpaid (12,19,26) = 3*260
    assert d["overdue"]["count"] == 3
    assert d["overdue"]["amount"] == "780.00"
    rep = client.get(
        "/api/v1/reports/overdue", params={"as_of": "2026-02-01"}, headers=auth_headers
    ).json()
    assert rep["total"] == 3 and rep["rows"][0][6] >= 1  # days_overdue


def test_customer_summary_populates_loan_totals(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    cust, scheme, loan = make_loan(client, auth_headers)
    s = client.get(f"/api/v1/customers/{cust}/summary", headers=auth_headers).json()
    assert s["active_loan_count"] == 1 and s["outstanding_amount"] == "1040.00"


def test_group_summary_populates_loan_totals(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    cust = client.post("/api/v1/customers", json=CUSTOMER, headers=auth_headers).json()["id"]
    g = client.post(
        "/api/v1/groups", json={"name": "Grp", "created_date": "2026-01-01"}, headers=auth_headers
    ).json()
    client.post(
        f"/api/v1/groups/{g['id']}/members", json={"customer_id": cust}, headers=auth_headers
    )
    scheme = client.post(
        "/api/v1/loan-schemes",
        json={"name": "Weekly", "weekly_interest_rate": "1.0", "duration_weeks": 4},
        headers=auth_headers,
    ).json()
    client.post(
        "/api/v1/loans",
        json={
            "customer_id": cust,
            "scheme_id": scheme["id"],
            "group_id": g["id"],
            "principal_amount": "1000",
            "disbursement_date": "2026-01-05",
        },
        headers=auth_headers,
    )
    s = client.get(f"/api/v1/groups/{g['id']}/summary", headers=auth_headers).json()
    assert s["active_loan_count"] == 1 and s["outstanding_amount"] == "1040.00"


def test_loan_portfolio_report_json_pdf_excel(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    cust, scheme, loan = make_loan(client, auth_headers)
    j = client.get("/api/v1/reports/loan-portfolio", headers=auth_headers).json()
    assert j["total"] == 1 and "outstanding_amount" in j["headers"]
    row = dict(zip(j["headers"], j["rows"][0], strict=False))
    assert row["principal_amount"] == "1000.00" and row["total_payable"] == "1040.00"

    pdf = client.get(
        "/api/v1/reports/loan-portfolio", params={"format": "pdf"}, headers=auth_headers
    )
    assert pdf.status_code == 200 and pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content[:4] == b"%PDF"

    xlsx = client.get(
        "/api/v1/reports/loan-portfolio", params={"format": "excel"}, headers=auth_headers
    )
    assert xlsx.status_code == 200 and "spreadsheetml.sheet" in xlsx.headers["content-type"]
    assert xlsx.content[:2] == b"PK"  # zip (xlsx) magic


def test_collections_report_period_and_export(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    cust, scheme, loan = make_loan(client, auth_headers)
    client.post(
        f"/api/v1/loans/{loan['id']}/collections",
        json={"amount": "260.00", "payment_date": "2026-01-12"},
        headers=auth_headers,
    )
    j = client.get(
        "/api/v1/reports/collections",
        params={"start": "2026-01-01", "end": "2026-01-31"},
        headers=auth_headers,
    ).json()
    assert j["total"] == 1
    outside = client.get(
        "/api/v1/reports/collections",
        params={"start": "2026-02-01", "end": "2026-02-28"},
        headers=auth_headers,
    ).json()
    assert outside["total"] == 0
    x = client.get(
        "/api/v1/reports/collections",
        params={"start": "2026-01-01", "end": "2026-01-31", "format": "excel"},
        headers=auth_headers,
    )
    assert x.content[:2] == b"PK"


def test_customer_loans_report(client: TestClient, auth_headers: dict[str, str]) -> None:
    cust, scheme, loan = make_loan(client, auth_headers)
    r = client.get(f"/api/v1/reports/customers/{cust}/loans", headers=auth_headers).json()
    assert r["total"] == 1


def test_export_no_floats() -> None:
    from app.services import export_service

    data = export_service.to_xlsx(sheet_name="s", headers=["a"], rows=[["1.00"]], title="t")
    assert isinstance(data, bytes) and data[:2] == b"PK"
    pdf = export_service.to_pdf(title="t", headers=["a"], rows=[["1.00"]])
    assert pdf[:4] == b"%PDF"
