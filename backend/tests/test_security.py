"""Security primitive tests: Argon2id hashing and AES-GCM envelope encryption."""

import pytest

from app.core.encryption import (
    EncryptionError,
    decrypt_text,
    encrypt_text,
)
from app.core.security import hash_password, needs_rehash, verify_password


def test_password_hash_uses_argon2id_and_verifies() -> None:
    hashed = hash_password("Correct Horse Battery Staple!42")

    assert hashed.startswith("$argon2id$")
    assert verify_password(hashed, "Correct Horse Battery Staple!42") is True
    assert verify_password(hashed, "wrong-password") is False
    assert needs_rehash(hashed) is False


def test_password_hashing_rejects_empty_values() -> None:
    with pytest.raises(ValueError):
        hash_password("")


def test_encryption_round_trip_and_context_binding() -> None:
    ciphertext = encrypt_text("Aadhaar-XXXX-XXXX-1234", "customer:aadhaar:abc")

    assert "Aadhaar" not in ciphertext
    assert decrypt_text(ciphertext, "customer:aadhaar:abc") == "Aadhaar-XXXX-XXXX-1234"
    with pytest.raises(EncryptionError):
        decrypt_text(ciphertext, "customer:aadhaar:other")


def test_encryption_detects_tampering() -> None:
    ciphertext = encrypt_text("secret", "context")
    version, _, payload = ciphertext.partition(".")
    tampered_payload = ("A" if payload[0] != "A" else "B") + payload[1:]

    with pytest.raises(EncryptionError):
        decrypt_text(f"{version}.{tampered_payload}", "context")
