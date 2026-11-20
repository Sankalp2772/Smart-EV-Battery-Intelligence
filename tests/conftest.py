import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from datetime import datetime, timezone
from typing import Dict, Any, Generator
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

import backend.app.db.session as session_module
# Configure test engine
test_sqlite_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
session_module.engine = test_sqlite_engine

from fastapi.testclient import TestClient
from backend.app.models.telemetry import TelemetryRecord
from backend.app.models.vehicle_profile import VehicleProfile
from backend.app.main import app
from backend.app.db.base import Base
from backend.app.db.session import get_db


@pytest.fixture(scope="session")
def test_engine():
    """Provide the isolated in-memory SQLite database engine for testing."""
    Base.metadata.create_all(bind=test_sqlite_engine)
    yield test_sqlite_engine
    Base.metadata.drop_all(bind=test_sqlite_engine)


@pytest.fixture
def db_session(test_engine) -> Generator[Session, None, None]:
    """Provide a clean, isolated database session for each test."""
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        # Clean table records after each test run
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())
        session.commit()
        session.close()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI TestClient with overridden get_db dependency."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def valid_telemetry_payload() -> Dict[str, Any]:
    """Sample valid telemetry record payload."""
    return {
        "vehicle_id": "TEST-EV-001",
        "timestamp": datetime(2026, 10, 29, 12, 0, 0, tzinfo=timezone.utc).isoformat(),
        "voltage": 395.2,
        "current": 42.5,
        "battery_temperature": 27.8,
        "soc": 82.0,
        "speed": 65.5,
        "odometer": 15200.4,
        "ambient_temperature": 21.0,
        "data_source": "simulator",
    }
