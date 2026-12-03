"""Shared FastAPI dependencies for authenticated, CSRF-protected endpoints."""

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import ApiError
from app.models.admin import Admin, AdminSession
from app.services import auth_service

SESSION_COOKIE = "fm_session"
MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def client_ip(request: Request) -> str | None:
    """Reverse-proxy aware client IP.

    Only trust X-Forwarded-For when the deployment is known to sit behind a
    single trusted proxy; otherwise fall back to the peer address.
    """

    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64] or None
    return request.client.host[:64] if request.client else None


def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
) -> AdminSession:
    row = auth_service.resolve_session(db, request.cookies.get(SESSION_COOKIE))
    if row is None:
        raise ApiError(401, "unauthorized", "Authentication required")
    if request.method.upper() in MUTATING_METHODS:
        supplied = request.headers.get("x-csrf-token")
        if not auth_service.validate_csrf(row, supplied):
            raise ApiError(403, "csrf_failed", "Invalid or missing CSRF token")
    return row


def get_current_admin(
    session_row: AdminSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> Admin:
    admin = db.get(Admin, session_row.admin_id)
    if admin is None or not admin.is_active:
        raise ApiError(401, "unauthorized", "Authentication required")
    return admin
