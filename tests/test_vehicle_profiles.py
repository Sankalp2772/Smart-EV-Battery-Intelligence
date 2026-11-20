"""Automated tests for Vehicle and Battery Profiles and Profile-Aware Analytics."""

import pytest
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.db.base import Base
from backend.app.main import app
from backend.app.db.session import get_db
from backend.app.schemas.vehicle_profile import VehicleProfileCreate, VehicleProfileUpdate
from backend.app.services.profile_service import ProfileService
from backend.app.services.analytics_service import AnalyticsService
from backend.app.schemas.analytics import AnomalyScanRequest
from ml.anomalies import detect_threshold_anomalies, ThresholdConfig
from ml.range import estimate_remaining_range
import pandas as pd


@pytest.fixture
def profile_test_db():
    """Create isolated in-memory SQLite database for profile unit testing."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


# -----------------------------------------------------------------------------
# 1. Profile Validation Tests
# -----------------------------------------------------------------------------

def test_profile_validation_success():
    """Valid profile with all specifications within physical limits."""
    p = VehicleProfileCreate(
        vehicle_id="TRUCK-01",
        display_name="Electric Heavy Hauler",
        battery_pack_name="CATL 350kWh LFP",
        nominal_voltage_v=600.0,
        minimum_voltage_v=450.0,
        maximum_voltage_v=700.0,
        battery_capacity_kwh=350.0,
        usable_capacity_kwh=330.0,
        temperature_warning_c=50.0,
        temperature_critical_c=65.0,
        maximum_discharge_current_a=400.0,
        data_source_type="hardware",
    )
    assert p.vehicle_id == "TRUCK-01"
    assert p.minimum_voltage_v == 450.0
    assert p.maximum_voltage_v == 700.0


def test_profile_rejects_min_voltage_ge_max_voltage():
    """Profile validator rejects minimum voltage >= maximum voltage."""
    with pytest.raises(ValueError, match="strictly less than maximum_voltage_v"):
        VehicleProfileCreate(
            vehicle_id="BAD-V",
            display_name="Faulty Voltage",
            minimum_voltage_v=450.0,
            maximum_voltage_v=400.0,
        )


def test_profile_rejects_warning_temp_ge_critical():
    """Profile validator rejects warning temperature >= critical temperature."""
    with pytest.raises(ValueError, match="strictly less than temperature_critical_c"):
        VehicleProfileCreate(
            vehicle_id="BAD-T",
            display_name="Faulty Temp",
            temperature_warning_c=65.0,
            temperature_critical_c=55.0,
        )


def test_profile_rejects_usable_capacity_gt_total():
    """Profile validator rejects usable capacity exceeding total capacity."""
    with pytest.raises(ValueError, match="cannot exceed total battery_capacity_kwh"):
        VehicleProfileCreate(
            vehicle_id="BAD-CAP",
            display_name="Faulty Cap",
            battery_capacity_kwh=50.0,
            usable_capacity_kwh=55.0,
        )


def test_profile_allows_unknown_specifications():
    """Specifications that are unknown remain genuinely None without fabricated defaults."""
    p = VehicleProfileCreate(
        vehicle_id="UNKNOWN-EV",
        display_name="Minimal Spec EV",
        data_source_type="uploaded_file",
    )
    assert p.nominal_voltage_v is None
    assert p.minimum_voltage_v is None
    assert p.maximum_voltage_v is None
    assert p.battery_capacity_kwh is None
    assert p.usable_capacity_kwh is None
    assert p.temperature_warning_c is None
    assert p.temperature_critical_c is None
    assert p.maximum_discharge_current_a is None


# -----------------------------------------------------------------------------
# 2. Profile CRUD API Tests
# -----------------------------------------------------------------------------

def test_profile_crud_endpoints(client: TestClient):
    """Test Create, Read, List, and Update profile endpoints via FastAPI."""
    vehicle_id = "API-EV-TEST-001"

    # 1. Create
    create_payload = {
        "vehicle_id": vehicle_id,
        "display_name": "API Test Shuttle",
        "battery_pack_name": "Modular 48V LFP",
        "nominal_voltage_v": 48.0,
        "minimum_voltage_v": 40.0,
        "maximum_voltage_v": 54.6,
        "battery_capacity_kwh": 3.8,
        "usable_capacity_kwh": 3.5,
        "temperature_warning_c": 42.0,
        "temperature_critical_c": 52.0,
        "maximum_discharge_current_a": 120.0,
        "data_source_type": "hardware",
    }
    res = client.post("/api/v1/profiles", json=create_payload)
    assert res.status_code == 201
    created = res.json()
    assert created["vehicle_id"] == vehicle_id
    assert created["nominal_voltage_v"] == 48.0

    # Duplicate creation returns 409 Conflict
    res_dup = client.post("/api/v1/profiles", json=create_payload)
    assert res_dup.status_code == 409

    # 2. Get by vehicle_id
    res_get = client.get(f"/api/v1/profiles/{vehicle_id}")
    assert res_get.status_code == 200
    assert res_get.json()["display_name"] == "API Test Shuttle"

    # Non-existent profile returns 404
    res_404 = client.get("/api/v1/profiles/NON-EXISTENT-EV-999")
    assert res_404.status_code == 404

    # 3. List profiles
    res_list = client.get("/api/v1/profiles")
    assert res_list.status_code == 200
    list_data = res_list.json()
    assert list_data["total"] >= 1
    assert any(item["vehicle_id"] == vehicle_id for item in list_data["items"])

    # 4. Update profile
    update_payload = {
        "display_name": "Updated Shuttle V2",
        "maximum_discharge_current_a": 150.0,
    }
    res_update = client.put(f"/api/v1/profiles/{vehicle_id}", json=update_payload)
    assert res_update.status_code == 200
    updated = res_update.json()
    assert updated["display_name"] == "Updated Shuttle V2"
    assert updated["maximum_discharge_current_a"] == 150.0
    assert updated["nominal_voltage_v"] == 48.0  # Preserved unchanged


# -----------------------------------------------------------------------------
# 3. Profile-Aware Voltage Anomaly Testing (48-60V vs 400V)
# -----------------------------------------------------------------------------

def test_48v_profile_does_not_trigger_false_low_voltage_fault():
    """
    Critical verification requirement:
    A 48-60V battery operating nominally at 55V must NOT trip a deep-discharge fault
    when evaluated with its vehicle-specific profile (under_voltage_fault = 48.0V).
    """
    # 48V-60V vehicle profile config
    low_volt_cfg = ThresholdConfig(
        under_voltage_fault=48.0,
        over_voltage_fault=67.2,
        over_temp_critical=55.0,
        over_temp_warning=45.0,
    )

    nominal_55v_df = pd.DataFrame([{
        "timestamp": "2026-11-05T12:00:00Z",
        "voltage": 55.2,
        "current": 20.0,
        "battery_temperature": 32.0,
        "soc": 80.0,
        "speed": 15.0,
    }])

    # Under 48-60V profile, 55.2V is within nominal [48.0, 67.2]
    anomalies_profile = detect_threshold_anomalies(nominal_55v_df, config=low_volt_cfg)
    assert len(anomalies_profile) == 0, "Nominal 55V must NOT trigger any anomaly with 48V profile"

    # Contrast with high-voltage 400V default config (under_voltage_fault = 280.0V)
    hv_cfg = ThresholdConfig(under_voltage_fault=280.0, over_voltage_fault=430.0)
    anomalies_hv = detect_threshold_anomalies(nominal_55v_df, config=hv_cfg)
    assert len(anomalies_hv) == 1
    assert anomalies_hv[0].signal == "voltage"
    assert anomalies_hv[0].is_fault is True
    assert "cutoff threshold (280.0 V)" in anomalies_hv[0].reason


def test_high_voltage_profile_correctly_uses_its_own_limits():
    """A 400V pack at 270V trips an under-voltage fault under its configured 300V limit."""
    hv_cfg = ThresholdConfig(
        under_voltage_fault=300.0,
        over_voltage_fault=420.0,
    )
    test_df = pd.DataFrame([{
        "timestamp": "2026-11-05T12:00:00Z",
        "voltage": 290.0,
        "current": 40.0,
        "battery_temperature": 30.0,
        "soc": 10.0,
        "speed": 40.0,
    }])

    anomalies = detect_threshold_anomalies(test_df, config=hv_cfg)
    assert len(anomalies) == 1
    assert anomalies[0].signal == "voltage"
    assert anomalies[0].threshold_or_expected == 300.0
    assert anomalies[0].is_fault is True


# -----------------------------------------------------------------------------
# 4. Range Estimation Capacity Unconfigured Handling
# -----------------------------------------------------------------------------

def test_range_estimation_unavailable_when_capacity_unknown():
    """
    Range estimation returns is_available=False with clear diagnostic reason
    when battery capacity is unconfigured (None), rather than fabricating a default.
    """
    telemetry = [{
        "timestamp": "2026-11-05T12:00:00Z",
        "voltage": 55.0,
        "current": 15.0,
        "battery_temperature": 30.0,
        "soc": 80.0,
        "speed": 20.0,
    }]

    result = estimate_remaining_range(
        telemetry_history=telemetry,
        battery_capacity_kwh=None,
    )
    assert result.is_available is False
    assert result.estimated_range_km is None
    assert "Battery capacity is unconfigured" in result.explanation
    assert len(result.limitations) > 0


# -----------------------------------------------------------------------------
# 5. Backward Compatibility with Existing Telemetry
# -----------------------------------------------------------------------------

def test_scan_telemetry_backward_compatibility():
    """
    When no vehicle profile is configured (e.g. unprofiled legacy vehicle),
    analytics gracefully applies default safety rules without crashing.
    """
    raw_records = [{
        "vehicle_id": "LEGACY-VEHICLE-NO-PROFILE",
        "timestamp": "2026-11-05T12:00:00Z",
        "voltage": 380.0,
        "current": 30.0,
        "battery_temperature": 30.0,
        "soc": 75.0,
        "speed": 50.0,
        "data_source": "simulator",
    }]
    # No profile config passed (None) -> uses default ThresholdConfig
    anomalies = detect_threshold_anomalies(pd.DataFrame(raw_records), config=None)
    assert len(anomalies) == 0  # 380V is within default 280-430V
