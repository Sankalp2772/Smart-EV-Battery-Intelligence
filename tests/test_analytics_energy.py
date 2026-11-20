"""Automated tests for numerical power integration and energy analysis."""

from datetime import datetime, timezone, timedelta
import pytest
from ml.energy import calculate_energy_consumption


def test_energy_constant_discharge(valid_telemetry_payload):
    """
    100 kW constant discharge for 1 hour (3600 seconds) must equal exactly 100.0 kWh.
    Voltage: 400 V, Current: 250 A -> P = (400 * 250)/1000 = 100 kW.
    """
    t0 = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)
    # 2 points spaced 3600 seconds apart with max_gap_seconds=4000
    r1 = valid_telemetry_payload.copy()
    r1["timestamp"] = t0.isoformat()
    r1["voltage"] = 400.0
    r1["current"] = 250.0  # 100 kW

    r2 = valid_telemetry_payload.copy()
    r2["timestamp"] = (t0 + timedelta(seconds=3600)).isoformat()
    r2["voltage"] = 400.0
    r2["current"] = 250.0  # 100 kW

    result = calculate_energy_consumption([r1, r2], max_gap_seconds=4000.0)
    assert result.discharge_kwh == pytest.approx(100.0, rel=1e-3)
    assert result.charge_kwh == 0.0
    assert result.net_energy_kwh == pytest.approx(100.0, rel=1e-3)
    assert result.integrated_intervals == 1


def test_energy_charging_negative_current(valid_telemetry_payload):
    """
    Charging / Regenerative braking: current < 0 A.
    50 kW charging for 30 minutes (1800 seconds) must accumulate 25.0 kWh of charge energy.
    Voltage: 400 V, Current: -125 A -> P = -50 kW.
    """
    t0 = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)
    r1 = valid_telemetry_payload.copy()
    r1["timestamp"] = t0.isoformat()
    r1["voltage"] = 400.0
    r1["current"] = -125.0

    r2 = valid_telemetry_payload.copy()
    r2["timestamp"] = (t0 + timedelta(seconds=1800)).isoformat()
    r2["voltage"] = 400.0
    r2["current"] = -125.0

    result = calculate_energy_consumption([r1, r2], max_gap_seconds=2000.0)
    assert result.discharge_kwh == 0.0
    assert result.charge_kwh == pytest.approx(25.0, rel=1e-3)
    # Net energy = discharge - charge = -25.0 kWh
    assert result.net_energy_kwh == pytest.approx(-25.0, rel=1e-3)


def test_energy_zero_crossing_transition(valid_telemetry_payload):
    """
    Verify trapezoidal integration with zero-crossing sub-interval resolution.
    At t=0: +40 kW (discharge). At t=10s: -40 kW (regen).
    Zero crossing occurs at t=5s.
    Discharge sub-interval (t=0 to 5s): triangle area = 0.5 * 40 * (5/3600) = 0.0278 kWh.
    Charge sub-interval (t=5 to 10s): triangle area = 0.5 * 40 * (5/3600) = 0.0278 kWh.
    Net energy = 0.0 kWh.
    """
    t0 = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)
    r1 = valid_telemetry_payload.copy()
    r1["timestamp"] = t0.isoformat()
    r1["voltage"] = 400.0
    r1["current"] = 100.0  # +40 kW

    r2 = valid_telemetry_payload.copy()
    r2["timestamp"] = (t0 + timedelta(seconds=10)).isoformat()
    r2["voltage"] = 400.0
    r2["current"] = -100.0  # -40 kW

    result = calculate_energy_consumption([r1, r2], max_gap_seconds=60.0)
    assert result.discharge_kwh == pytest.approx(0.0278, abs=1e-3)
    assert result.charge_kwh == pytest.approx(0.0278, abs=1e-3)
    assert result.net_energy_kwh == pytest.approx(0.0, abs=1e-3)


def test_energy_skips_large_time_gaps(valid_telemetry_payload):
    """
    Ensure gaps exceeding max_gap_seconds (e.g., parking / vehicle key-off)
    are skipped to prevent false phantom energy accumulation.
    """
    t0 = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)
    r1 = valid_telemetry_payload.copy()
    r1["timestamp"] = t0.isoformat()
    r1["voltage"] = 400.0
    r1["current"] = 50.0  # +20 kW

    # Normal step: 10 seconds later
    r2 = valid_telemetry_payload.copy()
    r2["timestamp"] = (t0 + timedelta(seconds=10)).isoformat()
    r2["voltage"] = 400.0
    r2["current"] = 50.0

    # 4-hour gap (parking): 14400 seconds later
    r3 = valid_telemetry_payload.copy()
    r3["timestamp"] = (t0 + timedelta(seconds=14410)).isoformat()
    r3["voltage"] = 400.0
    r3["current"] = 50.0

    # Normal step: 10 seconds after parking
    r4 = valid_telemetry_payload.copy()
    r4["timestamp"] = (t0 + timedelta(seconds=14420)).isoformat()
    r4["voltage"] = 400.0
    r4["current"] = 50.0

    result = calculate_energy_consumption([r1, r2, r3, r4], max_gap_seconds=120.0)
    assert result.skipped_large_gaps == 1
    assert result.integrated_intervals == 2
    # Only the two 10s intervals were integrated: 20 kW * 20s / 3600 = 0.111 kWh
    assert result.discharge_kwh == pytest.approx(0.111, abs=1e-3)
