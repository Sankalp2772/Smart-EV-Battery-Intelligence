"""Automated integration tests for Analytics API endpoints."""

from datetime import datetime, timezone, timedelta
import pytest
from simulator.generator import TelemetryGenerator


def test_api_temperature_forecast_with_records(client, valid_telemetry_payload):
    """Test POST /api/v1/analytics/temperature-forecast with supplied telemetry sequence."""
    base_time = datetime(2026, 10, 29, 12, 0, 0, tzinfo=timezone.utc)
    records = []
    for i in range(10):
        rec = valid_telemetry_payload.copy()
        rec["timestamp"] = (base_time + timedelta(seconds=i)).isoformat()
        rec["battery_temperature"] = 28.0 + (i * 0.1)
        records.append(rec)

    response = client.post(
        "/api/v1/analytics/temperature-forecast",
        json={"records": records, "horizon_steps": 5},
    )
    assert response.status_code == 200
    data = response.json()
    assert "current_temperature" in data
    assert "forecast_temperature" in data
    assert "baseline_persistence_temperature" in data
    assert data["forecast_horizon_steps"] == 5


def test_api_temperature_forecast_insufficient_records(client, valid_telemetry_payload):
    """Reject forecast request with fewer than 5 records with HTTP 400."""
    response = client.post(
        "/api/v1/analytics/temperature-forecast",
        json={"records": [valid_telemetry_payload], "horizon_steps": 5},
    )
    assert response.status_code == 400
    assert "minimum 5" in response.json()["detail"].lower()


def test_api_energy_summary_success(client, valid_telemetry_payload):
    """Test GET /api/v1/analytics/energy-summary for vehicle with stored telemetry."""
    vehicle_id = "ENERGY-API-EV-001"
    base_time = datetime(2026, 10, 29, 13, 0, 0, tzinfo=timezone.utc)

    # Ingest 10 records (each 10 seconds apart, 400V, 50A = 20 kW discharge)
    for i in range(10):
        rec = valid_telemetry_payload.copy()
        rec["vehicle_id"] = vehicle_id
        rec["timestamp"] = (base_time + timedelta(seconds=i * 10)).isoformat()
        rec["voltage"] = 400.0
        rec["current"] = 50.0  # 20 kW
        client.post("/api/v1/telemetry", json=rec)

    url = f"/api/v1/analytics/energy-summary?vehicle_id={vehicle_id}"
    response = client.get(url)
    assert response.status_code == 200
    data = response.json()
    assert data["vehicle_id"] == vehicle_id
    assert data["discharge_kwh"] > 0.0
    assert data["charge_kwh"] == 0.0
    assert data["net_energy_kwh"] == data["discharge_kwh"]
    assert data["integrated_intervals"] == 9


def test_api_energy_summary_not_found(client):
    """Return HTTP 404 when querying energy summary for an unknown vehicle."""
    response = client.get("/api/v1/analytics/energy-summary?vehicle_id=UNKNOWN-VEHICLE-999")
    assert response.status_code == 404
    assert "No telemetry found" in response.json()["detail"]


def test_api_remaining_range_success(client, valid_telemetry_payload):
    """Test GET /api/v1/analytics/remaining-range for vehicle with stored telemetry."""
    vehicle_id = "RANGE-API-EV-001"
    rec = valid_telemetry_payload.copy()
    rec["vehicle_id"] = vehicle_id
    rec["soc"] = 80.0
    client.post("/api/v1/telemetry", json=rec)

    url = f"/api/v1/analytics/remaining-range?vehicle_id={vehicle_id}&pack_capacity_kwh=60.0"
    response = client.get(url)
    assert response.status_code == 200
    data = response.json()
    assert data["vehicle_id"] == vehicle_id
    assert data["is_available"] is True
    assert data["estimated_range_km"] > 0.0
    assert data["min_range_km"] < data["estimated_range_km"] < data["max_range_km"]
    assert len(data["limitations"]) > 0


def test_api_remaining_range_unknown_vehicle(client):
    """Return unavailable result with explanation when vehicle has no data."""
    response = client.get("/api/v1/analytics/remaining-range?vehicle_id=NO-DATA-EV")
    assert response.status_code == 200
    data = response.json()
    assert data["is_available"] is False
    assert "No telemetry records exist" in data["explanation"]


def test_api_anomaly_scan_with_fault(client, valid_telemetry_payload):
    """Test POST /api/v1/analytics/anomalies detects injected critical over-temperature."""
    r_normal = valid_telemetry_payload.copy()
    r_fault = valid_telemetry_payload.copy()
    r_fault["timestamp"] = (
        datetime.fromisoformat(r_normal["timestamp"]) + timedelta(seconds=1)
    ).isoformat()
    r_fault["battery_temperature"] = 58.5  # Exceeds 55°C critical threshold

    response = client.post(
        "/api/v1/analytics/anomalies",
        json={"records": [r_normal, r_fault]},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["anomaly_count"] >= 1
    assert data["fault_count"] >= 1
    assert data["is_clean"] is False
    assert any(a["signal"] == "battery_temperature" and a["severity"] == "critical" for a in data["anomalies"])
