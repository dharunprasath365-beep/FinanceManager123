"""Versioned AES-256-GCM envelope encryption for sensitive fields and files.

Design notes:
* Keys never appear in logs, responses or database rows - only a version number.
* AAD binds a ciphertext to its context (e.g. ``customer:aadhaar:<uuid>``), so a
  ciphertext cannot be moved to another record and decrypted successfully.
* The envelope format is ``v<version>.<base64url(nonce || ciphertext || tag)>``.
* Automatic matching of face images is deliberately NOT performed here.
"""

import base64
import os
from functools import lru_cache

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings

_NONCE_BYTES = 12


class EncryptionError(RuntimeError):
    """Raised when no usable key exists or a ciphertext fails authentication."""


def _decode_key(value: str) -> bytes:
    try:
        key = base64.b64decode(value, validate=True)
    except (ValueError, TypeError) as exc:
        raise EncryptionError("Encryption key is not valid base64") from exc
    if len(key) != 32:
        raise EncryptionError("Encryption keys must decode to exactly 32 bytes")
    return key


@lru_cache(maxsize=1)
def _keyring() -> tuple[dict[int, bytes], int]:
    settings = get_settings()
    keys: dict[int, bytes] = {}

    previous = settings.data_encryption_keys.strip()
    if previous:
        for entry in previous.split(","):
            version_text, separator, key_text = entry.partition(":")
            if not separator:
                raise EncryptionError("DATA_ENCRYPTION_KEYS entries must be 'version:base64'")
            keys[int(version_text.strip())] = _decode_key(key_text.strip())

    current = settings.data_encryption_key.strip()
    version = settings.data_encryption_key_version
    if current:
        keys[version] = _decode_key(current)
    if not keys:
        raise EncryptionError("No data encryption key is configured")
    return keys, version


def clear_keyring_cache() -> None:
    """Testing helper: reload keys after environment/settings changes."""

    _keyring.cache_clear()


def encrypt_bytes(plaintext: bytes, aad: str) -> str:
    """Encrypt bytes and return an authenticated, versioned envelope string."""

    keys, current_version = _keyring()
    key = keys[current_version]
    nonce = os.urandom(_NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, aad.encode("utf-8"))
    payload = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")
    return f"v{current_version}.{payload}"


def decrypt_bytes(envelope: str, aad: str) -> bytes:
    """Decrypt a versioned envelope; raises EncryptionError on tampering."""

    try:
        version_text, separator, payload = envelope.partition(".")
        if not separator or not version_text.startswith("v"):
            raise EncryptionError("Malformed encryption envelope")
        version = int(version_text[1:])
        keys, _ = _keyring()
        raw = base64.urlsafe_b64decode(payload.encode("ascii"))
        if len(raw) <= _NONCE_BYTES:
            raise EncryptionError("Malformed encryption envelope")
        nonce, ciphertext = raw[:_NONCE_BYTES], raw[_NONCE_BYTES:]
        return AESGCM(keys[version]).decrypt(nonce, ciphertext, aad.encode("utf-8"))
    except (EncryptionError, KeyError, ValueError, InvalidTag) as exc:
        # Do not include key material, plaintext or tag details in the message.
        raise EncryptionError("Unable to decrypt the requested value") from exc


def encrypt_text(value: str, aad: str) -> str:
    return encrypt_bytes(value.encode("utf-8"), aad)


def decrypt_text(envelope: str, aad: str) -> str:
    return decrypt_bytes(envelope, aad).decode("utf-8")
