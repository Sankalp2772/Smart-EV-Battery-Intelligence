"""Automated tests for remaining driving range estimation."""

from datetime import datetime, timezone, timedelta
import pytest
from ml.range import estimate_remaining_range


def test_range_estimation_nominal(valid_telemetry_payload):
    """
    Test nominal range estimation with default 60 kWh pack.
    SoC = 85%, Reserve = 5% -> Effective SoC = 80%.
    Usable Energy = 60 * 0.80 = 48.0 kWh.
    Baseline rate = 0.18 kWh/km.
    Expected Range = 48.0 / 0.18 = 266.7 km.
    """
    payload = valid_telemetry_payload.copy()
    payload["soc"] = 85.0
    result = estimate_remaining_range([payload], battery_capacity_kwh=60.0)

    assert result.is_available is True
    assert result.usable_energy_kwh == pytest.approx(48.0, abs=0.1)
    assert result.estimated_range_km == pytest.approx(266.7, abs=0.5)
    assert result.min_range_km == pytest.approx(266.7 * 0.85, abs=0.5)
    assert result.max_range_km == pytest.approx(266.7 * 1.15, abs=0.5)
    assert result.consumption_source == "baseline_fallback"


def test_range_estimation_reserve_depleted(valid_telemetry_payload):
    """When SOC <= reserve buffer, range must be 0 km."""
    payload = valid_telemetry_payload.copy()
    payload["soc"] = 4.5  # Below 5% reserve
    result = estimate_remaining_range([payload], battery_capacity_kwh=60.0, reserve_soc_percent=5.0)

    assert result.is_available is True
    assert result.estimated_range_km == 0.0
    assert result.min_range_km == 0.0
    assert result.max_range_km == 0.0
    assert "safety reserve buffer" in result.explanation


def test_range_estimation_invalid_capacity(valid_telemetry_payload):
    """Return unavailable with explanation if pack capacity is non-positive."""
    result = estimate_remaining_range([valid_telemetry_payload], battery_capacity_kwh=-50.0)
    assert result.is_available is False
    assert "Invalid battery capacity" in result.explanation


def test_range_estimation_empty_telemetry():
    """Return unavailable with explanation when input telemetry is empty."""
    result = estimate_remaining_range([])
    assert result.is_available is False
    assert "No valid telemetry records" in result.explanation


def test_range_estimation_empirical_driving(valid_telemetry_payload):
    """
    Test empirical consumption calculation when valid driving distance exists.
    Travel 5.0 km while discharging 1.0 kWh of energy -> rate = 0.20 kWh/km.
    """
    t0 = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)
    # Start: odometer 1000.0 km
    r1 = valid_telemetry_payload.copy()
    r1["timestamp"] = t0.isoformat()
    r1["soc"] = 80.0
    r1["odometer"] = 1000.0
    r1["voltage"] = 400.0
    r1["current"] = 25.0  # 10 kW

    # End: odometer 1005.0 km (5 km driven) after 360 seconds (0.1 hours)
    # Energy = 10 kW * 0.1 h = 1.0 kWh
    r2 = valid_telemetry_payload.copy()
    r2["timestamp"] = (t0 + timedelta(seconds=360)).isoformat()
    r2["soc"] = 78.0
    r2["odometer"] = 1005.0
    r2["voltage"] = 400.0
    r2["current"] = 25.0

    result = estimate_remaining_range([r1, r2], battery_capacity_kwh=60.0)
    assert result.is_available is True
    assert result.consumption_source == "empirical_driving"
    # Rate = 1.0 kWh / 5 km = 0.20 kWh/km
    assert result.consumption_kwh_per_km == pytest.approx(0.20, abs=0.01)
    # Usable energy at 78% SoC (with 5% reserve) = 60 * 0.73 = 43.8 kWh
    # Range = 43.8 / 0.20 = 219.0 km
    assert result.estimated_range_km == pytest.approx(219.0, abs=2.0)
