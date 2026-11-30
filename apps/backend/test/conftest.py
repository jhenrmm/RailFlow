import os

# Tests must not depend on a developer's local .env file.  These are read by
# config at import time, so the defaults have to be in place before any test
# module is imported.
os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-not-for-production-use")
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("OPENROUTE_API_KEY", "test-openroute-key")
# Tests exercise the provider calls directly; caching is enabled explicitly
# in the test that checks it.
os.environ.setdefault("WEATHER_CACHE_TTL_SECONDS", "0")

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402


@pytest.fixture
def engine():
    from app.database import Base

    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    yield test_engine
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


@pytest.fixture
def session_factory(engine):
    return sessionmaker(bind=engine, autocommit=False, autoflush=False)


@pytest.fixture
def db_session(session_factory) -> Iterator[Session]:
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def api(engine, session_factory, monkeypatch):
    from app import main
    from app.database import get_db
    from app.services import rate_limit

    def override_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    rate_limit._attempts.clear()
    main.app.dependency_overrides[get_db] = override_db
    monkeypatch.setattr(main, "validate_settings", lambda: None)
    with TestClient(main.app) as client:
        yield client
    main.app.dependency_overrides.clear()


@pytest.fixture
def register_user(api):
    def register(email: str) -> dict[str, str]:
        response = api.post(
            "/auth/register",
            json={"email": email, "password": "safe-password-123"},
        )
        assert response.status_code == 201, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return register
