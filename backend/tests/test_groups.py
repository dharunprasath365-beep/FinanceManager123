"""Group creation, capacity limits and historical membership tests."""

from datetime import date

from fastapi.testclient import TestClient

CUSTOMERS = [
    {
        "full_name": "Group Member One",
        "phone": "9811111111",
        "address": "1, Street",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "pin_code": "600001",
    },
    {
        "full_name": "Group Member Two",
        "phone": "9822222222",
        "address": "2, Street",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "pin_code": "600002",
    },
]


def create_group(client: TestClient, headers: dict[str, str], **overrides):
    payload = {"name": "Morning Savings Group", "created_date": str(date(2026, 1, 5))}
    payload.update(overrides)
    response = client.post("/api/v1/groups", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def register(client: TestClient, headers: dict[str, str], payload: dict) -> str:
    response = client.post("/api/v1/customers", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_group_creation_and_sequence(client: TestClient, auth_headers: dict[str, str]) -> None:
    first = create_group(client, auth_headers)
    assert first["group_id"] == "GROUP-0001"
    assert first["capacity_min"] == 30 and first["capacity_max"] == 100
    second = create_group(client, auth_headers, name="Evening Group")
    assert second["group_id"] == "GROUP-0002"


def test_rejects_invalid_capacity(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/v1/groups",
        json={
            "name": "Bad Group",
            "created_date": "2026-01-05",
            "capacity_min": 90,
            "capacity_max": 20,
        },
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_membership_history_is_preserved(client: TestClient, auth_headers: dict[str, str]) -> None:
    group = create_group(client, auth_headers)
    customer_id = register(client, auth_headers, CUSTOMERS[0])

    added = client.post(
        f"/api/v1/groups/{group['id']}/members",
        json={"customer_id": customer_id},
        headers=auth_headers,
    )
    assert added.status_code == 201

    duplicate = client.post(
        f"/api/v1/groups/{group['id']}/members",
        json={"customer_id": customer_id},
        headers=auth_headers,
    )
    assert duplicate.status_code == 409

    removed = client.post(
        f"/api/v1/groups/{group['id']}/members/{customer_id}/remove?reason=left%20group",
        headers=auth_headers,
    )
    assert removed.status_code == 200
    assert removed.json()["is_active"] is False

    active = client.get(f"/api/v1/groups/{group['id']}/members", headers=auth_headers)
    assert active.json()["total"] == 0
    historical = client.get(
        f"/api/v1/groups/{group['id']}/members?active_only=false", headers=auth_headers
    )
    assert historical.json()["total"] == 1

    summary = client.get(f"/api/v1/groups/{group['id']}/summary", headers=auth_headers)
    assert summary.json()["active_members"] == 0
    assert summary.json()["historical_members"] == 1

    customer_groups = client.get(f"/api/v1/customers/{customer_id}/groups", headers=auth_headers)
    assert customer_groups.json() == []


def test_capacity_is_enforced(client: TestClient, auth_headers: dict[str, str]) -> None:
    group = create_group(client, auth_headers, capacity_min=1, capacity_max=1)
    first = register(client, auth_headers, CUSTOMERS[0])
    second = register(client, auth_headers, CUSTOMERS[1])

    assert (
        client.post(
            f"/api/v1/groups/{group['id']}/members",
            json={"customer_id": first},
            headers=auth_headers,
        ).status_code
        == 201
    )
    full = client.post(
        f"/api/v1/groups/{group['id']}/members",
        json={"customer_id": second},
        headers=auth_headers,
    )
    assert full.status_code == 422
    assert full.json()["error"]["code"] == "group_full"
