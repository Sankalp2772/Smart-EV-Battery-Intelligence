"""Synthetic EV Battery Telemetry Generator.

Generates realistic, physically-bounded synthetic telemetry data for testing,
benchmarking, and validation without physical hardware.
"""

from datetime import datetime, timezone, timedelta
import random
from typing import Dict, List, Optional, Any

from simulator.config import SimulationProfile


class TelemetryGenerator:
    """
    Simulates operational dynamics of an EV lithium-ion battery pack.

    Tracks state between calls (SOC, odometer, temperatures) to produce
    consistent temporal time-series data.
    """

    def __init__(
        self,
        vehicle_id: str = "SIM-EV-001",
        profile: Optional[SimulationProfile] = None,
        random_seed: Optional[int] = None,
    ):
        self.vehicle_id = vehicle_id
        self.profile = profile or SimulationProfile()
        if random_seed is not None:
            random.seed(random_seed)

        # Internal state tracking
        self.current_soc = self.profile.initial_soc
        self.current_odometer = self.profile.initial_odometer
        self.battery_temperature = self.profile.ambient_temperature + 2.0
        self.internal_resistance = 0.05  # Ohms (50 mOhm pack resistance)
        self.last_timestamp = datetime.now(timezone.utc)

    def generate_record(
        self,
        timestamp: Optional[datetime] = None,
        speed_kmh: Optional[float] = None,
        is_charging: bool = False,
    ) -> Dict[str, Any]:
        """
        Generate a single synthetic telemetry record.

        Sign convention:
        - Discharge: current > 0 A (driving load)
        - Charge / Regen: current < 0 A
        """
        ts = timestamp or (self.last_timestamp + timedelta(seconds=1))
        self.last_timestamp = ts

        if is_charging:
            speed = 0.0
            # Charging current: negative (flowing into battery)
            current = -round(random.uniform(20.0, 60.0), 2)
            # SOC increases
            self.current_soc = min(100.0, self.current_soc + 0.02)
        else:
            speed = speed_kmh if speed_kmh is not None else max(0.0, round(random.gauss(60.0, 15.0), 1))
            # Calculate discharge current proportional to vehicle speed and acceleration
            if speed > 0:
                base_current = (speed / 100.0) * 120.0
                current = round(max(5.0, random.gauss(base_current, 10.0)), 2)
                # SOC decreases
                self.current_soc = max(5.0, self.current_soc - (current / 3600.0 / self.profile.battery_capacity_ah) * 100.0)
                # Odometer advances (speed km/h * 1s / 3600s)
                self.current_odometer += round(speed / 3600.0, 4)
            else:
                current = 1.5  # Standby / idle current draw

        # Open circuit voltage based on SOC
        ocv = self.profile.min_voltage + (self.profile.max_voltage - self.profile.min_voltage) * (self.current_soc / 100.0)
        # Terminal voltage = OCV - (I * R)
        terminal_voltage = round(ocv - (current * self.internal_resistance), 2)
        # Ensure voltage stays within sensible bounds (respecting pack profile limits)
        safe_min = self.profile.min_voltage * 0.9 if self.profile.min_voltage else 280.0
        safe_max = self.profile.max_voltage * 1.05 if self.profile.max_voltage else 430.0
        terminal_voltage = max(safe_min, min(terminal_voltage, safe_max))

        # Battery temperature drift based on current and heat dissipation
        temp_delta = (abs(current) * 0.005) - (0.002 * (self.battery_temperature - self.profile.ambient_temperature))
        self.battery_temperature = round(max(-20.0, min(85.0, self.battery_temperature + temp_delta)), 2)

        return {
            "vehicle_id": self.vehicle_id,
            "timestamp": ts.isoformat(),
            "voltage": terminal_voltage,
            "current": current,
            "battery_temperature": self.battery_temperature,
            "soc": round(self.current_soc, 2),
            "speed": round(speed, 1),
            "odometer": round(self.current_odometer, 2),
            "ambient_temperature": self.profile.ambient_temperature,
            "data_source": "simulator",
        }

    def generate_batch(
        self,
        count: int = 10,
        interval_seconds: float = 1.0,
        start_time: Optional[datetime] = None,
        is_charging: bool = False,
    ) -> List[Dict[str, Any]]:
        """Generate a series of contiguous synthetic telemetry records."""
        records = []
        base_time = start_time or datetime.now(timezone.utc)

        for i in range(count):
            point_time = base_time + timedelta(seconds=i * interval_seconds)
            record = self.generate_record(timestamp=point_time, is_charging=is_charging)
            records.append(record)

        return records
