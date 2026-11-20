"""Automated tests for Live Simulator API and Ingestion Pipeline."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.models.telemetry import TelemetryRecord
from backend.app.models.vehicle_profile import VehicleProfile


def test_trigger_simulator_burst_success(client: TestClient, db_session: Session):
    """Test generating a finite telemetry burst for a simulated vehicle."""
    payload = {
        "vehicle_id": "SIM-BURST-001",
        "record_count": 25,
        "mode": "mixed",
        "interval_seconds": 1.0,
    }

    # Test the POST /api/v1/simulator/generate endpoint
    response = client.post("/api/v1/simulator/generate", json=payload)
    assert response.status_code == 201

    data = response.json()
    assert data["vehicle_id"] == "SIM-BURST-001"
    assert data["mode"] == "mixed"
    assert data["generated_count"] == 25
    assert data["inserted_count"] == 25
    assert data["duplicate_count"] == 0
    assert data["latest_timestamp"] is not None

    # Also test backward compatibility with /burst
    res_burst = client.post("/api/v1/simulator/burst", json=payload)
    assert res_burst.status_code == 201

    # Verify records persisted in DB through TelemetryService (25 from generate + 25 from burst)
    records = db_session.query(TelemetryRecord).filter(TelemetryRecord.vehicle_id == "SIM-BURST-001").all()
    assert len(records) == 50
    for r in records:
        assert r.data_source == "simulator"
        assert r.voltage > 0
        assert 0.0 <= r.soc <= 100.0
        # Instantaneous power must be computed by the backend service
        expected_kw = round((r.voltage * r.current) / 1000.0, 4)
        assert abs(r.instantaneous_power_kw - expected_kw) < 0.001

    # Verify minimal vehicle profile was created
    profile = db_session.query(VehicleProfile).filter(VehicleProfile.vehicle_id == "SIM-BURST-001").first()
    assert profile is not None
    assert profile.data_source_type == "simulator"


def test_trigger_simulator_burst_driving_and_charging(client: TestClient, db_session: Session):
    """Verify distinct driving and charging operational scenarios."""
    # 1. Driving mode
    res_drive = client.post(
        "/api/v1/simulator/burst",
        json={"vehicle_id": "SIM-DRIVE-01", "count": 10, "mode": "driving"},
    )
    assert res_drive.status_code == 201
    assert res_drive.json()["inserted_count"] == 10

    drive_records = db_session.query(TelemetryRecord).filter(TelemetryRecord.vehicle_id == "SIM-DRIVE-01").all()
    assert any(r.speed > 0 for r in drive_records)

    # 2. Charging mode
    res_charge = client.post(
        "/api/v1/simulator/burst",
        json={"vehicle_id": "SIM-CHARGE-01", "count": 10, "mode": "charging"},
    )
    assert res_charge.status_code == 201
    assert res_charge.json()["inserted_count"] == 10

    charge_records = db_session.query(TelemetryRecord).filter(TelemetryRecord.vehicle_id == "SIM-CHARGE-01").all()
    # In charging mode, current is negative (power into pack) and vehicle is stationary
    for r in charge_records:
        assert r.current < 0
        assert r.speed == 0.0
        assert r.instantaneous_power_kw < 0


def test_trigger_simulator_burst_validation_errors(client: TestClient):
    """Verify validation boundaries: empty vehicle_id, invalid mode, excessive count."""
    # Blank vehicle_id
    res_blank = client.post(
        "/api/v1/simulator/burst",
        json={"vehicle_id": "   ", "count": 10},
    )
    assert res_blank.status_code == 422

    # Excessive count > 500
    res_count = client.post(
        "/api/v1/simulator/generate",
        json={"vehicle_id": "SIM-01", "record_count": 600},
    )
    assert res_count.status_code == 422

    # Invalid operational mode
    res_mode = client.post(
        "/api/v1/simulator/burst",
        json={"vehicle_id": "SIM-01", "count": 10, "mode": "flying"},
    )
    assert res_mode.status_code == 422
