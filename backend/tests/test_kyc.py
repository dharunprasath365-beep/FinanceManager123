"""KYC document, photo, consent and decision workflow tests."""

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.services.face_matching_service import FaceMatchStatus

CUSTOMER = {
    "full_name": "Kavitha Raj",
    "phone": "9123456780",
    "address": "7, Velachery",
    "city": "Chennai",
    "state": "Tamil Nadu",
    "pin_code": "600042",
}
PNG = b"\x89PNG\r\n\x1a\n" + b"test-image-bytes" * 8
JPEG = b"\xff\xd8\xff\xe0" + b"test-image-bytes" * 8


def register(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post("/api/v1/customers", json=CUSTOMER, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def upload_document(
    client: TestClient, headers: dict[str, str], customer_id: str, **overrides
) -> str:
    data = {
        "document_type": overrides.pop("document_type", "voter_id"),
        "document_number_last4": overrides.pop("document_number_last4", "1234"),
    }
    data.update(overrides)
    response = client.post(
        f"/api/v1/customers/{customer_id}/documents",
        data=data,
        files={"front": ("document.png", PNG, "image/png")},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def consent(
    client: TestClient,
    headers: dict[str, str],
    customer_id: str,
    consent_type: str = "photo_capture",
) -> str:
    response = client.post(
        f"/api/v1/customers/{customer_id}/kyc/consent",
        json={"consent_type": consent_type, "confirmed": True},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def upload_photo(
    client: TestClient, headers: dict[str, str], customer_id: str, consent_id: str
) -> str:
    response = client.post(
        f"/api/v1/customers/{customer_id}/photos",
        data={"captured_at": "2026-12-02T10:00:00Z", "consent_id": consent_id},
        files={"photo": ("live.jpg", JPEG, "image/jpeg")},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_photo_upload_requires_consent(client: TestClient, auth_headers: dict[str, str]) -> None:
    customer_id = register(client, auth_headers)
    response = client.post(
        f"/api/v1/customers/{customer_id}/photos",
        data={"captured_at": "2026-12-02T10:00:00Z"},
        files={"photo": ("live.jpg", JPEG, "image/jpeg")},
        headers=auth_headers,
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "consent_required"


def test_file_type_and_size_validation(client: TestClient, auth_headers: dict[str, str]) -> None:
    customer_id = register(client, auth_headers)
    bad = client.post(
        f"/api/v1/customers/{customer_id}/documents",
        data={"document_type": "passport"},
        files={"front": ("fake.png", b"not-an-image", "image/png")},
        headers=auth_headers,
    )
    assert bad.status_code == 415

    too_large = b"\x89PNG\r\n\x1a\n" + b"x" * (get_settings().max_upload_mb * 1024 * 1024)
    large = client.post(
        f"/api/v1/customers/{customer_id}/documents",
        data={"document_type": "passport"},
        files={"front": ("big.png", too_large, "image/png")},
        headers=auth_headers,
    )
    assert large.status_code == 413


def test_full_aadhaar_number_is_not_accepted(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    customer_id = register(client, auth_headers)
    response = client.post(
        f"/api/v1/customers/{customer_id}/documents",
        data={"document_type": "aadhaar", "document_number": "123456789012"},
        files={"front": ("aadhaar.png", PNG, "image/png")},
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "full_aadhaar_not_accepted"


def test_document_preview_is_masked_and_secure(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    customer_id = register(client, auth_headers)
    doc_id = upload_document(client, auth_headers, customer_id)
    listing = client.get(f"/api/v1/customers/{customer_id}/documents", headers=auth_headers)
    assert listing.status_code == 200
    assert "storage_ref" not in listing.json()[0]
    assert listing.json()[0]["document_number_masked"] == "XXXX 1234"

    preview = client.get(
        f"/api/v1/customers/{customer_id}/documents/{doc_id}/content?side=front",
        headers=auth_headers,
    )
    assert preview.status_code == 200
    assert preview.content == PNG
    assert preview.headers["cache-control"].startswith("no-store")


def test_full_kyc_workflow_requires_manual_decision(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    customer_id = register(client, auth_headers)
    doc_id = upload_document(client, auth_headers, customer_id)
    consent_id = consent(client, auth_headers, customer_id)
    photo_id = upload_photo(client, auth_headers, customer_id, consent_id)

    submitted = client.post(
        f"/api/v1/customers/{customer_id}/kyc/submit",
        json={"document_id": doc_id, "photo_id": photo_id},
        headers=auth_headers,
    )
    assert submitted.status_code == 201
    verification_id = submitted.json()["id"]
    assert submitted.json()["status"] == "processing"

    no_face_consent = client.post(
        f"/api/v1/kyc/{verification_id}/match", headers=auth_headers
    )
    assert no_face_consent.status_code == 403
    assert no_face_consent.json()["error"]["code"] == "consent_required"

    consent(client, auth_headers, customer_id, "face_comparison")
    matched = client.post(f"/api/v1/kyc/{verification_id}/match", headers=auth_headers)
    assert matched.status_code == 200
    assert matched.json()["status"] == FaceMatchStatus.DISABLED.value
    assert matched.json()["score"] is None  # no invented scores

    current = client.get(f"/api/v1/customers/{customer_id}/kyc", headers=auth_headers)
    assert current.json()["status"] == "manual_review_required"

    rejected = client.post(
        f"/api/v1/kyc/{verification_id}/decision",
        json={"decision": "reject"},
        headers=auth_headers,
    )
    assert rejected.status_code == 422  # reason required

    approved = client.post(
        f"/api/v1/kyc/{verification_id}/decision",
        json={"decision": "approve"},
        headers=auth_headers,
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "verified"

    attempts = client.get(f"/api/v1/customers/{customer_id}/kyc/attempts", headers=auth_headers)
    assert attempts.json()["total"] == 1
    summary = client.get(f"/api/v1/customers/{customer_id}/summary", headers=auth_headers)
    assert summary.json()["kyc_status"] == "verified"
