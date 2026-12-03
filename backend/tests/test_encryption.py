"""Stage 1: versioned AES-GCM envelope encryption primitives."""

import base64

import pytest

from app.core.config import get_settings
from app.core.encryption import (
    EncryptionError,
    clear_keyring_cache,
    decrypt_text,
    encrypt_bytes,
    encrypt_text,
)


@pytest.fixture(autouse=True)
def _reset_keyring():
    clear_keyring_cache()
    yield
    clear_keyring_cache()


def test_round_trip_and_envelope_shape() -> None:
    ciphertext = encrypt_text("Aadhaar test value", "customer:aadhaar:test-id")
    assert ciphertext.startswith("v1.")
    assert decrypt_text(ciphertext, "customer:aadhaar:test-id") == "Aadhaar test value"


def test_plaintext_is_not_visible_in_ciphertext() -> None:
    ciphertext = encrypt_bytes(b"identity-document-bytes", "document:test-id")
    assert b"identity-document-bytes" not in base64.urlsafe_b64decode(ciphertext.split(".", 1)[1])


def test_wrong_aad_fails_closed() -> None:
    ciphertext = encrypt_text("secret", "customer:one")
    with pytest.raises(EncryptionError):
        decrypt_text(ciphertext, "customer:two")


def test_tampering_fails_closed() -> None:
    ciphertext = encrypt_text("secret", "customer:one")
    prefix, payload = ciphertext.split(".", 1)
    raw = bytearray(base64.urlsafe_b64decode(payload))
    raw[-1] ^= 0x01
    tampered = f"{prefix}.{base64.urlsafe_b64encode(bytes(raw)).decode('ascii')}"
    with pytest.raises(EncryptionError):
        decrypt_text(tampered, "customer:one")


def test_key_rotation_decrypts_old_versions(monkeypatch: pytest.MonkeyPatch) -> None:
    old_key = base64.b64encode(b"o" * 32).decode("ascii")
    new_key = base64.b64encode(b"n" * 32).decode("ascii")
    settings = get_settings()
    monkeypatch.setattr(settings, "data_encryption_key_version", 2)
    monkeypatch.setattr(settings, "data_encryption_key", new_key)
    monkeypatch.setattr(settings, "data_encryption_keys", f"1:{old_key}")
    clear_keyring_cache()

    old_envelope = encrypt_text("legacy", "context")
    monkeypatch.setattr(settings, "data_encryption_key", old_key)
    monkeypatch.setattr(settings, "data_encryption_key_version", 1)
    clear_keyring_cache()
    legacy = encrypt_text("legacy", "context")
    assert legacy.startswith("v1.")
    assert decrypt_text(legacy, "context") == "legacy"

    monkeypatch.setattr(settings, "data_encryption_key", new_key)
    monkeypatch.setattr(settings, "data_encryption_key_version", 2)
    clear_keyring_cache()
    assert decrypt_text(old_envelope, "context") == "legacy"
    assert decrypt_text(legacy, "context") == "legacy"
