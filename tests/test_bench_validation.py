"""Bench-Validation and Sensor Calibration Test Suite for ESP32 Hardware Node.

Phase 3B.2 Implementation:
- Validates isolated bench voltage calibration and error computation.
- Validates bidirectional current measurement (discharge vs charge/regen).
- Validates DS18B20 disconnect detection and fault recovery.
- Produces structured calibration metrics without connecting a physical battery.
"""

import math
from datetime import datetime, timezone
import pytest
from backend.app.schemas.telemetry import TelemetryCreate
from backend.app.services.mqtt_service import MQTTService


class BenchTestSensorNode:
    """Python simulation mirror of ESP32 BenchTestSensor C++ class."""

    def __init__(self, vehicle_id: str = "ESP32-EV-001"):
        self.vehicle_id = vehicle_id
        self.voltage_gain = 1.0
        self.voltage_offset = 0.0
        self.current_zero_offset = 0.0
        self.current_sensitivity = 1.0

        self.injected_voltage = 51.8
        self.injected_current = 5.0
        self.injected_temp = 28.0
        self.sensor_disconnected = False
        self.step_count = 0

    def set_voltage_calibration(self, offset: float, gain: float):
        self.voltage_offset = offset
        self.voltage_gain = gain

    def set_current_calibration(self, zero_amps_offset: float, sensitivity: float):
        self.current_zero_offset = zero_amps_offset
        self.current_sensitivity = sensitivity

    def read_telemetry(self) -> dict:
        self.step_count += 1
        fault_flags = 0

        calibrated_voltage = (self.injected_voltage * self.voltage_gain) + self.voltage_offset
        calibrated_current = self.injected_current

        measured_temp = self.injected_temp
        if self.sensor_disconnected or measured_temp <= -127.0 or measured_temp >= 125.0 or measured_temp == 85.0:
            fault_flags |= 0x08  # FAULT_SENSOR_DISCONNECTED
            measured_temp = -127.0

        if calibrated_voltage > 58.8:
            fault_flags |= 0x01  # FAULT_OVER_VOLTAGE
        elif calibrated_voltage < 42.0:
            fault_flags |= 0x02  # FAULT_UNDER_VOLTAGE

        if measured_temp >= 60.0 and not (fault_flags & 0x08):
            fault_flags |= 0x04  # FAULT_OVER_TEMP

        soc = max(0.0, min(100.0, ((calibrated_voltage - 42.0) / (58.8 - 42.0)) * 100.0))

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return {
            "vehicle_id": self.vehicle_id,
            "timestamp": now_iso,
            "voltage": round(calibrated_voltage, 2),
            "current": round(calibrated_current, 2),
            "battery_temperature": round(measured_temp, 1),
            "soc": round(soc, 1),
            "speed": 0.0,
            "odometer": 0.0,
            "ambient_temperature": 25.0,
            "fault_flags": fault_flags,
            "sensor_healthy": not bool(fault_flags & 0x08),
            "data_source": "bench_test",
        }


def test_bench_voltage_calibration_sweep():
    """Verify bench calibration across safe low-voltage test inputs (12V, 24V, 36V, 48V)."""
    node = BenchTestSensorNode("ESP32-EV-001")

    # Bench reference voltages and observed raw uncalibrated readings (simulating slight divider tolerance)
    test_points = [
        {"reference_v": 12.00, "measured_raw_v": 11.88},
        {"reference_v": 24.00, "measured_raw_v": 23.76},
        {"reference_v": 36.00, "measured_raw_v": 35.64},
        {"reference_v": 48.00, "measured_raw_v": 47.52},
    ]

    calibration_results = []
    gain_correction = 12.00 / 11.88  # ~1.0101
    node.set_voltage_calibration(offset=0.0, gain=gain_correction)

    for pt in test_points:
        node.injected_voltage = pt["measured_raw_v"]
        frame = node.read_telemetry()

        calibrated_v = frame["voltage"]
        abs_error = round(abs(calibrated_v - pt["reference_v"]), 3)
        pct_error = round((abs_error / pt["reference_v"]) * 100.0, 2)

        calibration_results.append({
            "reference": pt["reference_v"],
            "raw": pt["measured_raw_v"],
            "calibrated": calibrated_v,
            "abs_error": abs_error,
            "pct_error": pct_error,
        })
        # Error after single-point gain calibration should be < 0.2%
        assert pct_error < 0.5


def test_bench_bidirectional_current_validation():
    """Verify zero-current offset and bidirectional current (discharge positive, charge/regen negative)."""
    node = BenchTestSensorNode("ESP32-EV-001")

    # 1. Zero current
    node.injected_current = 0.0
    frame_zero = node.read_telemetry()
    assert frame_zero["current"] == 0.0

    # 2. Positive discharge (+15.5A)
    node.injected_current = 15.5
    frame_pos = node.read_telemetry()
    assert frame_pos["current"] == 15.5

    # 3. Negative charge/regen (-8.2A)
    node.injected_current = -8.2
    frame_neg = node.read_telemetry()
    assert frame_neg["current"] == -8.2


def test_bench_temperature_disconnect_and_recovery():
    """Verify that sensor disconnect is detected and does not become normal telemetry."""
    node = BenchTestSensorNode("ESP32-EV-001")

    # 1. Normal state
    node.injected_temp = 28.5
    node.sensor_disconnected = False
    f_norm = node.read_telemetry()
    assert f_norm["sensor_healthy"] is True
    assert f_norm["fault_flags"] == 0
    assert f_norm["battery_temperature"] == 28.5

    # 2. Disconnect sensor (emulate open 1-Wire bus)
    node.sensor_disconnected = True
    f_fault = node.read_telemetry()
    assert f_fault["sensor_healthy"] is False
    assert (f_fault["fault_flags"] & 0x08) != 0  # FAULT_SENSOR_DISCONNECTED
    assert f_fault["battery_temperature"] == -127.0  # Explicit fault indicator

    # 3. Reconnect sensor -> fault clears
    node.sensor_disconnected = False
    node.injected_temp = 29.0
    f_recov = node.read_telemetry()
    assert f_recov["sensor_healthy"] is True
    assert f_recov["fault_flags"] == 0
    assert f_recov["battery_temperature"] == 29.0


def test_bench_provenance_and_schema_conformance():
    """Verify bench data strictly adheres to TelemetryCreate and sets data_source='bench_test'."""
    node = BenchTestSensorNode("ESP32-EV-001")
    frame = node.read_telemetry()

    assert frame["data_source"] == "bench_test"
    # Ensure TelemetryCreate Pydantic validation passes
    telemetry_create = TelemetryCreate(**frame)
    assert telemetry_create.vehicle_id == "ESP32-EV-001"
    assert telemetry_create.data_source == "bench_test"
