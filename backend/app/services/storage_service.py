"""Private, encrypted-at-rest object storage backed by a local directory.

Only opaque references are stored in PostgreSQL. Files are never placed under a
public web root and are only readable through authenticated, audited endpoints.
"""

import re
from pathlib import Path

from app.core.config import get_settings
from app.core.encryption import decrypt_bytes, encrypt_bytes
from app.core.errors import ApiError
from app.utils.id_generator import new_uuid

_REF_PATTERN = re.compile(r"^local-encrypted:([0-9a-f-]{36})$")


class StorageService:
    def __init__(self) -> None:
        self.root = Path(get_settings().storage_root)

    @staticmethod
    def aad(customer_id: str, purpose: str, ref: str) -> str:
        return f"customer:{customer_id}:{purpose}:{ref}"

    def _path(self, ref: str) -> Path:
        match = _REF_PATTERN.fullmatch(ref)
        if match is None:
            raise ApiError(500, "invalid_storage_ref", "Invalid storage reference")
        return self.root / f"{match.group(1)}.enc"

    def store(self, content: bytes, *, customer_id: str, purpose: str) -> str:
        ref = f"local-encrypted:{new_uuid()}"
        path = self._path(ref)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            encrypt_bytes(content, self.aad(customer_id, purpose, ref)), encoding="ascii"
        )
        return ref

    def read(self, ref: str, *, customer_id: str, purpose: str) -> bytes:
        path = self._path(ref)
        if not path.is_file():
            raise ApiError(404, "file_missing", "The requested file is not available")
        try:
            return decrypt_bytes(
                path.read_text(encoding="ascii"), self.aad(customer_id, purpose, ref)
            )
        except (UnicodeDecodeError, OSError) as exc:
            raise ApiError(500, "file_unreadable", "The requested file could not be read") from exc

    def remove(self, ref: str) -> None:
        """Intended only for an approved retention/deletion job."""

        path = self._path(ref)
        if path.is_file():
            path.unlink()


storage = StorageService()
