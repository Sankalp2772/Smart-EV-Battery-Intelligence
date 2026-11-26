"""Hardware Emulator and Test Runner for ESP32 Firmware Telemetry.

Validates the ESP32 firmware telemetry serialization, 48V battery dynamics,
fault boundary conditions, and MQTT ingestion pipeline compatibility without
requiring physical silicon or an attached battery.
"""

import json
import math
import time
from datetime import datetime, timezone


class Esp32SimulatedBatteryNode:
    """Python simulation replicating exact C++ SimulatedSensor logic from ESP32 firmware."""

    def __init__(self, vehicle_id: str = "ESP32-EV-001"):
        self.vehicle_id = vehicle_id
        self.step_count = 0
        self.voltage = 54.6
        self.current = 10.0
        self.battery_temp = 28.5
        self.ambient_temp = 25.0
        self.soc = 85.0
        self.speed = 25.0
        self.odometer = 142.5
        self.inject_thermal_anomaly = False
        self.inject_voltage_sag = False

    def read_telemetry(self) -> dict:
        self.step_count += 1

        # 1. Driving dynamics
        target_speed = 35.0 + 15.0 * math.sin(self.step_count * 0.08)
        if target_speed < 0:
            target_speed = 0.0
        self.speed = round(target_speed, 1)

        # 2. Current draw
        if self.speed < 2.0:
            self.current = 0.5
        else:
            self.current = round(4.0 + (self.speed * 0.65) + (math.sin(self.step_count * 0.2) * 3.0), 2)

        # 3. Odometer
        self.odometer = round(self.odometer + (self.speed * (2.0 / 3600.0)), 2)

        # 4. Coulomb counting
        amp_seconds = self.current * 2.0
        delta_soc = (amp_seconds / 108000.0) * 100.0
        self.soc = max(5.0, round(self.soc - delta_soc, 1))

        # 5. Pack voltage for 48V pack (42.0V min to 58.8V max)
        ocv = 42.0 + (self.soc / 100.0) * (58.8 - 42.0)
        ir_drop = self.current * 0.08
        self.voltage = round(ocv - ir_drop, 2)

        if self.inject_voltage_sag:
            self.voltage = round(self.voltage - 15.0, 2)

        # 6. Thermal dynamics
        joule_heating = (self.current ** 2 * 0.08) * 0.001
        dissipation = (self.battery_temp - self.ambient_temp) * 0.005
        self.battery_temp = round(self.battery_temp + (joule_heating - dissipation), 2)

        if self.inject_thermal_anomaly:
            self.battery_temp = round(self.battery_temp + 2.5, 2)

        # Formulate payload exactly as ESP32 serializeTelemetryJson outputs
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        return {
            "vehicle_id": self.vehicle_id,
            "timestamp": now_iso,
            "voltage": self.voltage,
            "current": self.current,
            "battery_temperature": self.battery_temp,
            "soc": self.soc,
            "speed": self.speed,
            "odometer": self.odometer,
            "ambient_temperature": self.ambient_temp,
        }


def test_firmware_telemetry_schema():
    """Verify generated firmware frames conform to backend TelemetryCreate schema."""
    from backend.app.schemas.telemetry import TelemetryCreate

    node = Esp32SimulatedBatteryNode("ESP32-EV-001")
    frame = node.read_telemetry()

    # Validate against Pydantic schema
    validated = TelemetryCreate(**frame)
    assert validated.vehicle_id == "ESP32-EV-001"
    assert 42.0 <= validated.voltage <= 58.8
    assert validated.battery_temperature < 60.0
    assert 0.0 <= validated.soc <= 100.0


def test_firmware_48v_boundary_dynamics():
    """Verify 48V battery thresholds and fault states."""
    node = Esp32SimulatedBatteryNode("ESP32-EV-001")
    
    # Run 10 steps
    for _ in range(10):
        frame = node.read_telemetry()
        assert 40.0 <= frame["voltage"] <= 59.0
        assert frame["battery_temperature"] < 60.0

    # Inject thermal anomaly
    node.inject_thermal_anomaly = True
    for _ in range(15):
        frame = node.read_telemetry()
    assert frame["battery_temperature"] >= 60.0  # Hit cutoff


if __name__ == "__main__":
    test_firmware_telemetry_schema()
    test_firmware_48v_boundary_dynamics()
    print("ESP32 Firmware Emulator Tests Passed Cleanly!")
