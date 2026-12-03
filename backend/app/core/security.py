"""Password hashing and verification using Argon2id.

Argon2id is memory-hard and resistant to both side-channel and GPU attacks.
Parameters are explicit so they can be reviewed and upgraded over time.
"""

import hashlib
import hmac
import secrets

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65_536,  # 64 MiB
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def hash_password(password: str) -> str:
    """Return an encoded Argon2id hash suitable for database storage."""

    if not password:
        raise ValueError("Password must not be empty")
    return _password_hasher.hash(password)


def verify_password(stored_hash: str, password: str) -> bool:
    """Constant-time verification; returns False for malformed or wrong hashes."""

    try:
        return _password_hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(stored_hash: str) -> bool:
    """True when a stored hash uses older/weak parameters."""

    try:
        return _password_hasher.check_needs_rehash(stored_hash)
    except (InvalidHashError, ValueError):
        return True


def generate_session_token() -> str:
    """High-entropy opaque token; only its hash is persisted."""

    return secrets.token_urlsafe(48)


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """SHA-256 hex digest suitable for indexed token lookup."""

    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_equal(left: str, right: str) -> bool:
    """Constant-time comparison for CSRF/session values."""

    return hmac.compare_digest(left, right)
