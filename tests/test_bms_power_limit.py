"""Unit and API tests for BMS Safe Power Limit prediction."""

from datetime import datetime, timezone, timedelta
from ml.power_limit import calculate_bms_power_limit


def _build_series(temps, current=30.0, voltage=51.8):
    base_time = datetime(2026, 12, 10, 10, 0, 0, tzinfo=timezone.utc)
    records = []
    for i, t in enumerate(temps):
        records.append(
            {
                "vehicle_id": "BMS-TEST-01",
                "timestamp": (base_time + timedelta(seconds=i * 2)).isoformat(),
                "voltage": voltage,
                "current": current,
                "instantaneous_power_kw": round((voltage * current) / 1000.0, 4),
                "battery_temperature": t,
                "soc": 75.0 - (i * 0.2),
                "speed": 35.0,
                "odometer": 100.0 + i * 0.02,
                "ambient_temperature": 25.0,
            }
        )
    return records


def test_bms_power_limit_optimal_headroom():
    """Full rated power should be safe when pack temperature is well below warning limit."""
    records = _build_series([28.0, 28.1, 28.2, 28.3, 28.4], current=25.0, voltage=51.8)
    result = calculate_bms_power_limit(
        telemetry_history=records,
        nominal_voltage_v=51.8,
        max_discharge_current_a=60.0,
        temp_warning_c=50.0,
        temp_critical_c=60.0,
    )
    assert result.is_available is True
    assert result.status == "OPTIMAL"
    assert result.derating_required is False
    assert result.recommended_max_power_kw == result.rated_max_power_kw
    assert result.thermal_headroom_c > 20.0


def test_bms_power_limit_derates_near_limit():
    """Recommended power cap must derate below rated power when approaching thermal limit."""
    records = _build_series([46.0, 46.8, 47.4, 48.0, 48.5], current=55.0, voltage=51.8)
    result = calculate_bms_power_limit(
        telemetry_history=records,
        nominal_voltage_v=51.8,
        max_discharge_current_a=60.0,
        temp_warning_c=50.0,
        temp_critical_c=60.0,
    )
    assert result.status in {"DERATE_REQUIRED", "CAUTION"}
    assert result.recommended_max_power_kw < result.rated_max_power_kw
    assert result.derating_percent > 10.0


def test_bms_power_limit_critical_cutoff():
    """Critical temperature breach must command immediate 0.0 kW cutoff."""
    records = _build_series([58.5, 59.2, 59.8, 60.2, 60.5], current=40.0, voltage=51.8)
    result = calculate_bms_power_limit(
        telemetry_history=records,
        nominal_voltage_v=51.8,
        max_discharge_current_a=60.0,
        temp_warning_c=50.0,
        temp_critical_c=60.0,
    )
    assert result.status == "CRITICAL_THROTTLE"
    assert result.recommended_max_power_kw == 0.0
    assert result.recommended_max_current_a == 0.0


def test_api_bms_power_limit_uses_profile_specs(client, valid_telemetry_payload):
    """GET /api/v1/analytics/bms-power-limit resolves specs from enrolled VehicleProfile."""
    vehicle_id = "CUSTOM-BMS-EV"
    profile_payload = {
        "vehicle_id": vehicle_id,
        "display_name": "Custom BMS Pack",
        "battery_pack_name": "14S Li-ion",
        "nominal_voltage_v": 51.8,
        "minimum_voltage_v": 42.0,
        "maximum_voltage_v": 58.8,
        "battery_capacity_kwh": 2.5,
        "usable_capacity_kwh": 2.3,
        "temperature_warning_c": 46.0,
        "temperature_critical_c": 56.0,
        "maximum_discharge_current_a": 50.0,
        "data_source_type": "hardware",
    }
    res_prof = client.post("/api/v1/profiles", json=profile_payload)
    assert res_prof.status_code == 201

    base_time = datetime(2026, 12, 10, 11, 0, 0, tzinfo=timezone.utc)
    for i in range(6):
        rec = valid_telemetry_payload.copy()
        rec["vehicle_id"] = vehicle_id
        rec["timestamp"] = (base_time + timedelta(seconds=i * 2)).isoformat()
        rec["voltage"] = 51.5
        rec["current"] = 45.0
        rec["battery_temperature"] = 44.0 + i * 0.2  # approaching 46.0°C warning
        client.post("/api/v1/telemetry", json=rec)

    response = client.get(f"/api/v1/analytics/bms-power-limit?vehicle_id={vehicle_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["vehicle_id"] == vehicle_id
    assert data["temp_limit_c"] == 46.0
    assert data["rated_max_power_kw"] == 2.59
    assert data["recommended_max_power_kw"] < 2.59
    assert data["derating_required"] is True
