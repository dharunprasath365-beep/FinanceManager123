"""Audit logging helper.

Callers decide when to commit; the function only stages the append-only record.
Sensitive values must never be passed in ``details``.
"""

from typing import Any

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.utils.id_generator import new_uuid


def record(
    session: Session,
    action: str,
    *,
    admin_id: str | None = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    created_at,
) -> AuditLog:
    entry = AuditLog(
        id=new_uuid(),
        admin_id=admin_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        ip_address=ip_address,
        user_agent=user_agent,
        created_at=created_at,
    )
    session.add(entry)
    return entry
