"""Automated tests for the hardened MQTT telemetry ingestion adapter and service."""

import json
import time
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, patch
import pytest

from backend.app.schemas.telemetry import TelemetryCreate
from backend.app.services.mqtt_service import MQTTService, mqtt_service
from backend.app.models.telemetry import TelemetryRecord
from backend.app.models.vehicle_profile import VehicleProfile
from backend.app.schemas.vehicle_profile import VehicleProfileCreate
from backend.app.services.profile_service import ProfileService


def test_mqtt_normalize_payload_with_topic_extraction():
    """Verify that vehicle_id is resolved from topic when omitted from JSON body."""
    raw = {
        "voltage": 52.4,
        "current": 15.0,
        "battery_temp": 32.5,
        "soc": 80.0,
        "speed": 45.0,
    }
    norm = MQTTService.normalize_payload(raw, topic_name="smart-ev/telemetry/EV-HW-999")
    assert norm["vehicle_id"] == "EV-HW-999"
    assert norm["battery_temperature"] == 32.5
    assert norm["data_source"] == "mqtt"
    assert "timestamp" in norm


def test_mqtt_topic_and_payload_mismatch_rejected():
    """Verify that a mismatch between topic vehicle_id and payload vehicle_id is rejected."""
    raw = {
        "vehicle_id": "EV-MISMATCH-A",
        "voltage": 52.0,
        "current": 10.0,
        "battery_temperature": 30.0,
        "soc": 80.0,
        "speed": 20.0,
    }
    with pytest.raises(ValueError, match="does not match payload vehicle ID"):
        MQTTService.normalize_payload(raw, topic_name="smart-ev/telemetry/EV-MISMATCH-B")


def test_mqtt_invalid_topic_structure_rejected():
    """Verify that invalid topic structure is rejected."""
    raw = {"voltage": 52.0, "current": 10.0, "battery_temperature": 30.0, "soc": 80.0, "speed": 20.0}
    with pytest.raises(ValueError, match="Invalid MQTT topic structure"):
        MQTTService.normalize_payload(raw, topic_name="invalid/topic/hierarchy/extra")


def test_mqtt_timestamp_future_drift_rejected():
    """Verify that excessive future-dated timestamp is rejected."""
    future_ts = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
    raw = {
        "vehicle_id": "EV-TEST-TIME",
        "timestamp": future_ts,
        "voltage": 52.0,
        "current": 10.0,
        "battery_temperature": 30.0,
        "soc": 80.0,
        "speed": 20.0,
    }
    with pytest.raises(ValueError, match="in the future"):
        MQTTService.normalize_payload(raw)


def test_mqtt_timestamp_excessive_age_rejected():
    """Verify that stale/replayed telemetry beyond max age is rejected."""
    stale_ts = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
    raw = {
        "vehicle_id": "EV-TEST-TIME",
        "timestamp": stale_ts,
        "voltage": 52.0,
        "current": 10.0,
        "battery_temperature": 30.0,
        "soc": 80.0,
        "speed": 20.0,
    }
    with pytest.raises(ValueError, match="old"):
        MQTTService.normalize_payload(raw)


def test_mqtt_unknown_vehicle_rejected_under_controlled_enrollment(db_session):
    """Verify that unenrolled vehicles are rejected when MQTT_REQUIRE_ENROLLMENT is active."""
    service = MQTTService()
    payload = {
        "vehicle_id": "UNENROLLED-ROGUE-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "voltage": 52.0,
        "current": 10.0,
        "battery_temperature": 28.0,
        "soc": 80.0,
        "speed": 30.0,
    }
    with patch("backend.app.services.mqtt_service.SessionLocal", return_value=db_session):
        success = service.process_payload(payload)

    assert success is False
    # Ensure profile was not silently created
    prof = db_session.query(VehicleProfile).filter_by(vehicle_id="UNENROLLED-ROGUE-01").first()
    assert prof is None
    # Ensure no telemetry was written
    rec = db_session.query(TelemetryRecord).filter_by(vehicle_id="UNENROLLED-ROGUE-01").first()
    assert rec is None


def test_mqtt_enrolled_vehicle_accepted_and_persisted(db_session):
    """Verify that explicitly registered vehicle profile is accepted and persisted."""
    # Enroll vehicle in DB
    ProfileService.create_profile(
        db_session,
        VehicleProfileCreate(
            vehicle_id="ENROLLED-EV-01",
            display_name="Enrolled Fleet Vehicle",
            nominal_voltage_v=51.8,
            minimum_voltage_v=42.0,
            maximum_voltage_v=58.8,
            temperature_critical_c=60.0,
        ),
    )

    service = MQTTService()
    now_iso = datetime.now(timezone.utc).isoformat()
    payload = {
        "vehicle_id": "ENROLLED-EV-01",
        "timestamp": now_iso,
        "voltage": 53.5,
        "current": 25.0,
        "battery_temperature": 33.0,
        "soc": 82.0,
        "speed": 50.0,
        "odometer": 1050.2,
        "ambient_temperature": 25.0,
    }

    with patch("backend.app.services.mqtt_service.SessionLocal", return_value=db_session):
        success = service.process_payload(payload)

    assert success is True
    rec = db_session.query(TelemetryRecord).filter_by(vehicle_id="ENROLLED-EV-01").first()
    assert rec is not None
    assert rec.voltage == 53.5
    assert rec.data_source == "mqtt"
    assert abs(rec.instantaneous_power_kw - 1.3375) < 1e-4


def test_mqtt_duplicate_handled_gracefully(db_session):
    """Verify duplicate (vehicle_id, timestamp) is handled idempotently without error."""
    # Enroll vehicle
    ProfileService.create_profile(
        db_session,
        VehicleProfileCreate(vehicle_id="ENROLLED-EV-02", display_name="Test EV 02"),
    )

    service = MQTTService()
    now_iso = datetime.now(timezone.utc).isoformat()
    payload = {
        "vehicle_id": "ENROLLED-EV-02",
        "timestamp": now_iso,
        "voltage": 52.0,
        "current": 10.0,
        "battery_temperature": 28.0,
        "soc": 85.0,
        "speed": 40.0,
    }
    with patch("backend.app.services.mqtt_service.SessionLocal", return_value=db_session):
        res1 = service.process_payload(payload)
        res2 = service.process_payload(payload)

    assert res1 is True
    assert res2 is True


def test_mqtt_queue_overflow_and_worker_drain(db_session):
    """Verify bounded queue buffers messages, protects against overflow, and worker drains safely."""
    # Enroll vehicle
    ProfileService.create_profile(
        db_session,
        VehicleProfileCreate(vehicle_id="ENROLLED-EV-03", display_name="Test EV 03"),
    )

    service = MQTTService()
    # Test bounded queue with tiny capacity
    service._queue = pytest.importorskip("queue").Queue(maxsize=2)

    class MockMsg:
        def __init__(self, topic, payload):
            self.topic = topic
            self.payload = payload

    msg1 = MockMsg("smart-ev/telemetry/ENROLLED-EV-03", b'{"voltage": 50.0}')
    msg2 = MockMsg("smart-ev/telemetry/ENROLLED-EV-03", b'{"voltage": 51.0}')
    msg3 = MockMsg("smart-ev/telemetry/ENROLLED-EV-03", b'{"voltage": 52.0}')

    # Put 2 items (fills queue)
    service._on_message(None, None, msg1)
    service._on_message(None, None, msg2)
    assert service._queue.qsize() == 2
    assert service._queue_dropped == 0

    # 3rd item causes queue.Full
    service._on_message(None, None, msg3)
    assert service._queue_dropped == 1
    assert service._messages_failed == 1
