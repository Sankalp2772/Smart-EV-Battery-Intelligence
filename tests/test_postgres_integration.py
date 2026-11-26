"""Integration tests specifically validating PostgreSQL database persistence and error handling."""

import os
import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import settings
from backend.app.models.telemetry import TelemetryRecord
from backend.app.models.vehicle_profile import VehicleProfile
from backend.app.schemas.telemetry import TelemetryCreate, TelemetryBatchCreate
from backend.app.services.telemetry_service import TelemetryService
from backend.app.services.profile_service import ProfileService


@pytest.fixture(scope="module")
def pg_session():
    """Yield a direct database session to the actual PostgreSQL database if available."""
    # Read the real configured PostgreSQL URL from the .env file or fallback setting
    from dotenv import dotenv_values
    env_vals = dotenv_values(".env")
    pg_url = env_vals.get("DATABASE_URL", settings.DATABASE_URL)
    if not pg_url or not pg_url.startswith("postgresql"):
        pytest.skip("PostgreSQL not configured in .env DATABASE_URL")

    engine = create_engine(pg_url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        pytest.skip(f"PostgreSQL server not reachable at {pg_url}: {exc}")

    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_postgresql_dialect_and_connection(pg_session):
    """Verify that PostgreSQL engine dialect is active and connects."""
    res = pg_session.execute(text("SELECT version()")).scalar()
    assert "PostgreSQL" in res


def test_postgresql_table_indexes_and_unique_constraint(pg_session):
    """Verify that composite index and unique constraint uq_vehicle_timestamp exist in PostgreSQL."""
    idx_query = text("""
        SELECT indexname FROM pg_indexes 
        WHERE tablename = 'telemetry_records'
    """)
    indexes = [r[0] for r in pg_session.execute(idx_query).fetchall()]
    assert "ix_vehicle_timestamp_desc" in indexes
    assert "uq_vehicle_timestamp" in indexes


def test_postgresql_duplicate_prevention(pg_session):
    """Verify deduplication behavior on duplicate (vehicle_id, timestamp)."""
    import uuid
    vid = f"PG-TEST-DEDUP-{uuid.uuid4().hex[:6]}"
    ts = datetime(2026, 11, 20, 10, 0, 0, tzinfo=timezone.utc)
    rec1 = TelemetryCreate(
        vehicle_id=vid,
        timestamp=ts,
        voltage=52.0,
        current=20.0,
        battery_temperature=28.0,
        soc=85.0,
        speed=40.0,
        data_source="test",
    )
    rec2 = TelemetryCreate(
        vehicle_id=vid,
        timestamp=ts,
        voltage=52.0,
        current=20.0,
        battery_temperature=28.0,
        soc=85.0,
        speed=40.0,
        data_source="test",
    )
    batch_payload = TelemetryBatchCreate(records=[rec1, rec2])
    res = TelemetryService.ingest_batch(pg_session, batch_payload)
    assert res.inserted_count == 1
    assert res.failed_count == 1


def test_postgresql_utc_timestamp_fidelity(pg_session):
    """Verify UTC timestamp microsecond precision and round-trip fidelity."""
    import uuid
    vid = f"PG-TEST-TIME-{uuid.uuid4().hex[:6]}"
    exact_ts = datetime(2026, 11, 20, 10, 30, 45, 123456, tzinfo=timezone.utc)
    rec = TelemetryCreate(
        vehicle_id=vid,
        timestamp=exact_ts,
        voltage=54.2,
        current=10.0,
        battery_temperature=30.0,
        soc=90.0,
        speed=25.0,
        data_source="test",
    )
    TelemetryService.ingest_single(pg_session, rec)
    stored = TelemetryService.get_latest(pg_session, vid)
    assert stored is not None
    assert stored.timestamp.replace(tzinfo=timezone.utc) == exact_ts
