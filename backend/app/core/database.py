"""SQLAlchemy 2.0 engine, session factory and FastAPI dependency.

Financial writes must always be wrapped in an explicit transaction by the
service layer; the dependency merely owns the session lifecycle.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import get_settings

settings = get_settings()

engine = create_engine(
    settings.database_url,
    echo=settings.db_echo,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


class Base(DeclarativeBase):
    """Declarative base shared by every ORM model and Alembic migrations."""


def get_db() -> Generator:
    """Yield one database session per request and always close it."""

    with SessionLocal() as session:
        yield session
