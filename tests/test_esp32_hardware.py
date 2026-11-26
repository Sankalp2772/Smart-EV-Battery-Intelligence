"""Tests for ESP32 Hardware Integration and Firmware Telemetry.

Validates that the ESP32 telemetry structures, 48V battery thresholds,
and ingestion normalization are compliant with the backend pipeline.
"""

from datetime import datetime, timezone
import pytest
from backend.app.schemas.telemetry import TelemetryCreate
from backend.app.services.mqtt_service import MQTTService
from hardware.esp32.test.test_firmware_telemetry import Esp32SimulatedBatteryNode


def test_esp32_firmware_telemetry_generation():
    """Verify ESP32 node generates valid 48V battery telemetry."""
    node = Esp32SimulatedBatteryNode("ESP32-EV-001")
    frame = node.read_telemetry()

    assert frame["vehicle_id"] == "ESP32-EV-001"
    assert "timestamp" in frame
    assert 42.0 <= frame["voltage"] <= 58.8
    assert frame["battery_temperature"] < 60.0
    assert 0.0 <= frame["soc"] <= 100.0

    # Ensure Pydantic validates cleanly
    validated = TelemetryCreate(**frame)
    assert validated.vehicle_id == "ESP32-EV-001"


def test_esp32_mqtt_normalization_and_topic_integrity():
    """Verify MQTTService normalizes ESP32 payloads correctly."""
    node = Esp32SimulatedBatteryNode("ESP32-EV-001")
    frame = node.read_telemetry()
    topic = "smart-ev/telemetry/ESP32-EV-001"

    normalized = MQTTService.normalize_payload(frame, topic_name=topic)

    assert normalized["vehicle_id"] == "ESP32-EV-001"
    assert normalized["data_source"] == "mqtt"
    assert normalized["voltage"] == frame["voltage"]
    assert normalized["battery_temperature"] == frame["battery_temperature"]


def test_esp32_cutoff_temperature_detection():
    """Verify critical 60°C thermal cutoff detection."""
    node = Esp32SimulatedBatteryNode("ESP32-EV-001")
    node.inject_thermal_anomaly = True

    over_temp = False
    for _ in range(20):
        frame = node.read_telemetry()
        if frame["battery_temperature"] >= 60.0:
            over_temp = True
            break

    assert over_temp is True
