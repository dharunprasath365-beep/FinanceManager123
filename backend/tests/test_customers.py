"""Customer registration, ID generation, search and archival tests."""

from fastapi.testclient import TestClient

CUSTOMER = {
    "full_name": "Arun Kumar",
    "phone": "9876543210",
    "address": "12, Anna Nagar",
    "city": "Chennai",
    "state": "Tamil Nadu",
    "pin_code": "600040",
    "preferred_language": "ta",
}


def test_unauthenticated_customer_access_is_denied(client: TestClient) -> None:
    assert client.get("/api/v1/customers").status_code == 401


def test_register_customer_generates_unique_sequential_id(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    first = client.post("/api/v1/customers", json=CUSTOMER, headers=auth_headers)
    assert first.status_code == 201, first.text
    assert first.json()["customer_id"] == "CUS-000001"
    assert first.json()["phone"] == "9876543210"

    second_payload = {**CUSTOMER, "phone": "9876543211", "full_name": "Meena Kumari"}
    second = client.post("/api/v1/customers", json=second_payload, headers=auth_headers)
    assert second.status_code == 201
    assert second.json()["customer_id"] == "CUS-000002"


def test_duplicate_phone_is_rejected(client: TestClient, auth_headers: dict[str, str]) -> None:
    assert client.post("/api/v1/customers", json=CUSTOMER, headers=auth_headers).status_code == 201
    duplicate = client.post("/api/v1/customers", json=CUSTOMER, headers=auth_headers)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "duplicate_customer"


def test_search_by_name_id_and_phone(client: TestClient, auth_headers: dict[str, str]) -> None:
    created = client.post("/api/v1/customers", json=CUSTOMER, headers=auth_headers).json()
    for term in (created["customer_id"], "Arun", "9876543210"):
        response = client.get(f"/api/v1/customers?search={term}", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["total"] == 1


def test_archive_keeps_customer_record(client: TestClient, auth_headers: dict[str, str]) -> None:
    created = client.post("/api/v1/customers", json=CUSTOMER, headers=auth_headers).json()
    response = client.post(
        f"/api/v1/customers/{created['id']}/archive?reason=loan%20closed", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["status"] == "archived"
    assert client.get(f"/api/v1/customers/{created['id']}", headers=auth_headers).status_code == 200


def test_invalid_phone_and_pin_are_rejected(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    bad_phone = client.post(
        "/api/v1/customers", json={**CUSTOMER, "phone": "12345"}, headers=auth_headers
    )
    assert bad_phone.status_code == 422
    bad_pin = client.post(
        "/api/v1/customers", json={**CUSTOMER, "pin_code": "123"}, headers=auth_headers
    )
    assert bad_pin.status_code == 422
