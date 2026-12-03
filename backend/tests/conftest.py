"""Shared test fixtures.

Unit/route tests use an in-memory SQLite database with the same SQLAlchemy
metadata as production. PostgreSQL-specific behaviour is covered by tests
marked ``integration`` against a live database.
"""

import base64
import os

# Set safe test values BEFORE importing application modules (settings are cached).
# Force-set (not setdefault) so contaminated ambient env cannot break tests.
os.environ["ENVIRONMENT"] = "test"
os.environ["SECRET_KEY"] = "test-only-secret-key-at-least-32-characters-long"
os.environ["DATA_ENCRYPTION_KEY"] = base64.b64encode(b"0123456789abcdef0123456789abcdef").decode()
os.environ["FACE_MATCH_PROVIDER"] = "disabled"

from collections.abc import Generator  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Admin, AdminSession  # noqa: E402,F401 - register tables

TEST_ENGINE = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    future=True,
)
TestingSessionLocal = sessionmaker(
    bind=TEST_ENGINE, autoflush=False, expire_on_commit=False, future=True
)


@pytest.fixture(autouse=True)
def prepare_database() -> Generator[None, None, None]:
    # isolate global in-process rate limiters per test
    from app.main import api_limiter
    from app.services.auth_service import login_limiter

    api_limiter.clear()
    login_limiter.clear()
    Base.metadata.create_all(TEST_ENGINE)
    yield
    Base.metadata.drop_all(TEST_ENGINE)


@pytest.fixture
def session() -> Generator[Session, None, None]:
    with TestingSessionLocal() as db:
        yield db


@pytest.fixture
def admin(session: Session):
    from app.services.auth_service import bootstrap_admin, login_limiter

    login_limiter.clear()
    return bootstrap_admin(
        session,
        username="admin",
        email="admin@example.invalid",
        password="Stage2-Strong-Password-42",
        full_name="Test Administrator",
    )


@pytest.fixture
def auth_headers(client: TestClient, admin) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "Stage2-Strong-Password-42"},
    )
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["csrf_token"]}


@pytest.fixture
def client(session: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
