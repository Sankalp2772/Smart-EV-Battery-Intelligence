"""Automated tests for instantaneous power calculation and sign convention."""

import pytest
from backend.app.schemas.telemetry import calculate_instantaneous_power_kw


def test_power_calculation_discharging_positive():
    """
    Sign Convention: Discharging.
    Current > 0 A: Battery delivers power to the powertrain.
    Instantaneous power must be positive (> 0 kW).
    """
    voltage = 400.0  # Volts
    current = 50.0   # Amperes (discharge)
    # P = (400.0 * 50.0) / 1000.0 = 20.0 kW
    power = calculate_instantaneous_power_kw(voltage, current)
    assert power == 20.0
    assert power > 0.0


def test_power_calculation_charging_negative():
    """
    Sign Convention: Charging / Regenerative braking.
    Current < 0 A: Power flows into the battery.
    Instantaneous power must be negative (< 0 kW).
    """
    voltage = 380.0  # Volts
    current = -25.0  # Amperes (charging / regen)
    # P = (380.0 * -25.0) / 1000.0 = -9.5 kW
    power = calculate_instantaneous_power_kw(voltage, current)
    assert power == -9.5
    assert power < 0.0


def test_power_calculation_idle_zero():
    """
    Sign Convention: At rest / idle.
    Current == 0 A: Zero net instantaneous power.
    """
    voltage = 390.0
    current = 0.0
    power = calculate_instantaneous_power_kw(voltage, current)
    assert power == 0.0


@pytest.mark.parametrize(
    "voltage,current,expected_kw",
    [
        (350.0, 100.0, 35.0),
        (800.0, 250.0, 200.0),      # High voltage EV architecture
        (400.0, -150.0, -60.0),     # DC fast charging
        (372.5, 12.4, 4.619),       # Precision rounding (372.5 * 12.4 / 1000 = 4.619)
    ],
)
def test_power_calculation_varied_loads(voltage, current, expected_kw):
    """Verify calculation accuracy across typical EV operating voltages and currents."""
    power = calculate_instantaneous_power_kw(voltage, current)
    assert pytest.approx(power, rel=1e-3) == expected_kw
