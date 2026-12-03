"""Input and uploaded-file validation helpers."""

import re

from app.core.errors import ApiError

_PHONE = re.compile(r"^(?:\+91)?[6-9]\d{9}$")
_PIN = re.compile(r"^[1-9]\d{5}$")

MIME_JPEG = "image/jpeg"
MIME_PNG = "image/png"
MIME_WEBP = "image/webp"
MIME_PDF = "application/pdf"

DOCUMENT_MIMES = {MIME_JPEG, MIME_PNG, MIME_WEBP, MIME_PDF}
PHOTO_MIMES = {MIME_JPEG, MIME_PNG, MIME_WEBP}


def normalize_phone(value: str) -> str:
    cleaned = re.sub(r"[\s\-()]", "", value.strip())
    if not _PHONE.match(cleaned):
        raise ApiError(422, "invalid_phone", "Enter a valid 10-digit Indian mobile number")
    return cleaned[-10:]


def validate_pin_code(value: str) -> str:
    cleaned = value.strip()
    if not _PIN.match(cleaned):
        raise ApiError(422, "invalid_pin_code", "Enter a valid 6-digit PIN code")
    return cleaned


def mask_identifier(value: str, visible: int = 4) -> str:
    """Return a masked form safe for ordinary screens and reports."""

    digits = re.sub(r"\D", "", value)
    if not digits:
        return "—"
    if len(digits) <= visible:
        # Only the last digits were supplied (e.g. masked Aadhaar entry).
        return f"XXXX {digits[-visible:]}"
    hidden = "X" * (len(digits) - visible)
    masked = hidden + digits[-visible:]
    return " ".join(masked[i : i + 4] for i in range(0, len(masked), 4))


def detect_mime(content: bytes) -> str | None:
    """Validate content by magic bytes rather than trusting the file name."""

    if content.startswith(b"\xff\xd8\xff"):
        return MIME_JPEG
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return MIME_PNG
    if content.startswith(b"%PDF-"):
        return MIME_PDF
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return MIME_WEBP
    return None


def validate_upload(
    *,
    content: bytes,
    declared_content_type: str,
    allowed: set[str],
    max_bytes: int,
) -> str:
    """Return the verified MIME type or raise a safe validation error."""

    if not content:
        raise ApiError(422, "empty_file", "The uploaded file is empty")
    if len(content) > max_bytes:
        raise ApiError(413, "file_too_large", "The uploaded file is too large")
    detected = detect_mime(content)
    if detected is None or detected not in allowed:
        raise ApiError(415, "unsupported_file_type", "Unsupported file type")
    if declared_content_type not in allowed and declared_content_type != "application/octet-stream":
        raise ApiError(415, "unsupported_file_type", "Declared file type is not allowed")
    return detected
