"""Identifier generation helpers.

Business IDs come from a database-backed counter, locked for update on
PostgreSQL, so concurrent registrations cannot produce duplicate IDs.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.counter import Counter


def new_uuid() -> str:
    """Timestamp-independent UUID4 as a 36-character string."""

    return str(uuid.uuid4())


def next_business_id(session: Session, name: str, prefix: str, width: int = 6) -> str:
    """Atomically increment a counter and return e.g. ``CUS-000001``.

    The caller must commit the transaction. SQLite (test-only) does not support
    row locks, so the statement is used without FOR UPDATE there.
    """

    statement = select(Counter).where(Counter.name == name)
    if session.bind is not None and session.bind.dialect.name != "sqlite":
        statement = statement.with_for_update()
    row = session.scalar(statement)
    if row is None:
        row = Counter(name=name, value=0)
        session.add(row)
        session.flush()
    row.value += 1
    session.flush()
    return f"{prefix}-{row.value:0{width}d}"
