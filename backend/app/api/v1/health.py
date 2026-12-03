"""Liveness/readiness probe that verifies real PostgreSQL connectivity."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import __version__
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import ApiError
from app.schemas.common import HealthResponse

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse, summary="Service and database health")
def health(session: Session = Depends(get_db)) -> HealthResponse:
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise ApiError(503, "database_unavailable", "Database is not available") from exc

    settings = get_settings()
    return HealthResponse(
        status="ok",
        database="ok",
        environment=settings.environment,
        version=__version__,
        timestamp=datetime.now(UTC),
    )
