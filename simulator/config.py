"""Configuration and operating profiles for synthetic telemetry generation."""

from dataclasses import dataclass


@dataclass
class SimulationProfile:
    """Operational parameters for synthetic EV battery pack simulation."""

    nominal_voltage: float = 400.0        # Pack nominal voltage (V)
    min_voltage: float = 300.0            # Cutoff voltage (V)
    max_voltage: float = 420.0            # Full-charge voltage (V)
    battery_capacity_ah: float = 75.0     # Nominal capacity in Ampere-hours (Ah)
    max_discharge_current: float = 250.0  # Peak discharge current (A)
    max_regen_current: float = 80.0       # Peak regenerative charging current (A)
    ambient_temperature: float = 25.0     # Default ambient temperature (°C)
    initial_soc: float = 85.0             # Initial state of charge (%)
    initial_odometer: float = 12500.0     # Initial odometer (km)
