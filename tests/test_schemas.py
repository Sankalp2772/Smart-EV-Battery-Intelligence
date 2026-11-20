"""Automated tests for Pydantic schema validation rules."""

from datetime import datetime, timezone
import pytest
from pydantic import ValidationError

from backend.app.schemas.telemetry import TelemetryCreate


def test_valid_telemetry_schema(valid_telemetry_payload):
    """Confirm a valid telemetry payload instantiates TelemetryCreate successfully."""
    record = TelemetryCreate(**valid_telemetry_payload)
    assert record.vehicle_id == "TEST-EV-001"
    assert record.voltage == 395.2
    assert record.current == 42.5
    assert record.soc == 82.0
    assert record.speed == 65.5


@pytest.mark.parametrize("invalid_soc", [-0.1, -25.0, 100.1, 150.0])
def test_reject_impossible_soc(valid_telemetry_payload, invalid_soc):
    """Reject State of Charge outside [0.0, 100.0]."""
    payload = valid_telemetry_payload.copy()
    payload["soc"] = invalid_soc
    with pytest.raises(ValidationError) as exc_info:
        TelemetryCreate(**payload)
    assert "soc" in str(exc_info.value)


@pytest.mark.parametrize("invalid_speed", [-0.1, -45.0])
def test_reject_negative_speed(valid_telemetry_payload, invalid_speed):
    """Reject negative vehicle speeds."""
    payload = valid_telemetry_payload.copy()
    payload["speed"] = invalid_speed
    with pytest.raises(ValidationError) as exc_info:
        TelemetryCreate(**payload)
    assert "speed" in str(exc_info.value)


@pytest.mark.parametrize("invalid_voltage", [0.0, -10.0, 1500.0])
def test_reject_invalid_voltage(valid_telemetry_payload, invalid_voltage):
    """Reject non-positive or excessively high voltage values."""
    payload = valid_telemetry_payload.copy()
    payload["voltage"] = invalid_voltage
    with pytest.raises(ValidationError) as exc_info:
        TelemetryCreate(**payload)
    assert "voltage" in str(exc_info.value)


@pytest.mark.parametrize("invalid_temp", [-55.0, 130.0])
def test_reject_out_of_bounds_temperature(valid_telemetry_payload, invalid_temp):
    """Reject battery temperatures outside physical limits (-50°C to 120°C)."""
    payload = valid_telemetry_payload.copy()
    payload["battery_temperature"] = invalid_temp
    with pytest.raises(ValidationError) as exc_info:
        TelemetryCreate(**payload)
    assert "battery_temperature" in str(exc_info.value)


@pytest.mark.parametrize("missing_field", ["vehicle_id", "timestamp", "voltage", "current", "soc", "speed"])
def test_reject_missing_required_fields(valid_telemetry_payload, missing_field):
    """Reject payloads missing mandatory telemetry fields."""
    payload = valid_telemetry_payload.copy()
    del payload[missing_field]
    with pytest.raises(ValidationError) as exc_info:
        TelemetryCreate(**payload)
    assert missing_field in str(exc_info.value)


@pytest.mark.parametrize("blank_id", ["", "   ", "\t\n"])
def test_reject_empty_vehicle_id(valid_telemetry_payload, blank_id):
    """Reject empty or whitespace vehicle identifiers."""
    payload = valid_telemetry_payload.copy()
    payload["vehicle_id"] = blank_id
    with pytest.raises(ValidationError) as exc_info:
        TelemetryCreate(**payload)
    assert "vehicle_id" in str(exc_info.value)


def test_reject_malformed_timestamp(valid_telemetry_payload):
    """Reject malformed timestamp strings."""
    payload = valid_telemetry_payload.copy()
    payload["timestamp"] = "invalid-date-format-string"
    with pytest.raises(ValidationError) as exc_info:
        TelemetryCreate(**payload)
    assert "timestamp" in str(exc_info.value)


def test_naive_timestamp_standardized_to_utc(valid_telemetry_payload):
    """Ensure timezone-naive datetime inputs are assigned UTC timezone."""
    payload = valid_telemetry_payload.copy()
    payload["timestamp"] = datetime(2026, 10, 29, 14, 30, 0)  # Naive
    record = TelemetryCreate(**payload)
    assert record.timestamp.tzinfo is not None
    assert record.timestamp.tzinfo == timezone.utc


def test_reject_negative_odometer(valid_telemetry_payload):
    """Reject negative odometer values."""
    payload = valid_telemetry_payload.copy()
    payload["odometer"] = -5.0
    with pytest.raises(ValidationError) as exc_info:
        TelemetryCreate(**payload)
    assert "odometer" in str(exc_info.value)
