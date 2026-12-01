"""Automated tests for Battery State of Health (SoH) and degradation analytics."""

from datetime import datetime, timezone, timedelta
import pytest
import pandas as pd
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.main import app
from backend.app.db.base import Base
from backend.app.db.session import get_db
from backend.app.models.telemetry import TelemetryRecord
from backend.app.models.vehicle_profile import VehicleProfile
from backend.app.models.soh import BatterySoHRecord
from backend.app.services.soh_service import SoHService
from backend.app.schemas.soh import BatterySoHResponse, DegradationTrendPoint


# =========================================================================
# Scenario 1: Coulomb Throughput & Sign Convention
# =========================================================================
def test_coulomb_throughput_calculation():
    """Verify charge (I < 0) and discharge (I > 0) integration."""
    base_time = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
    records = []

    # 1 hour discharge at 10A -> 10 Ah
    for i in range(3601):
        records.append({
            "timestamp": (base_time + timedelta(seconds=i)).isoformat(),
            "voltage": 50.0,
            "current": 10.0,
            "soc": 100.0 - (i / 3600.0) * 20.0,
            "battery_temperature": 25.0,
        })

    # 30 min charge at -20A -> 10 Ah
    charge_start = base_time + timedelta(seconds=3601)
    for i in range(1801):
        records.append({
            "timestamp": (charge_start + timedelta(seconds=i)).isoformat(),
            "voltage": 54.0,
            "current": -20.0,
            "soc": 80.0 + (i / 1800.0) * 20.0,
            "battery_temperature": 28.0,
        })

    df = pd.DataFrame(records)
    charge_ah, discharge_ah, intervals = SoHService.calculate_coulomb_throughput(df)

    assert 9.9 <= discharge_ah <= 10.1
    assert 9.9 <= charge_ah <= 10.1
    assert intervals > 5000


# =========================================================================
# Scenario 2: Irregular Sampling & Gaps
# =========================================================================
def test_irregular_sampling_and_large_gaps():
    """Verify large time gaps (parking / key-off) are skipped without phantom Ah."""
    base_time = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
    records = [
        {"timestamp": base_time.isoformat(), "current": 10.0},
        {"timestamp": (base_time + timedelta(seconds=10)).isoformat(), "current": 10.0},
        # 1-hour gap (should be skipped)
        {"timestamp": (base_time + timedelta(seconds=3610)).isoformat(), "current": 10.0},
        {"timestamp": (base_time + timedelta(seconds=3620)).isoformat(), "current": 10.0},
    ]
    df = pd.DataFrame(records)
    _, discharge_ah, intervals = SoHService.calculate_coulomb_throughput(df, max_gap_seconds=120.0)

    # 20 seconds total at 10A = 10 * (20/3600) = 0.0556 Ah
    assert intervals == 2
    assert 0.05 <= discharge_ah <= 0.06


# =========================================================================
# Scenario 3: Internal Resistance from Load Transitions
# =========================================================================
def test_internal_resistance_load_transition():
    """Test R = |ΔV / ΔI| during a 10A current step."""
    base_time = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
    records = [
        # Idle: 0A, 52.0V
        {"timestamp": base_time.isoformat(), "voltage": 52.0, "current": 0.0, "soc": 80.0, "battery_temperature": 25.0},
        # Step to 20A discharge: Voltage drops by 1.0V to 51.0V -> R = 1.0V / 20A = 0.050 Ohm = 50 mOhm
        {"timestamp": (base_time + timedelta(seconds=1)).isoformat(), "voltage": 51.0, "current": 20.0, "soc": 80.0, "battery_temperature": 25.0},
        # Steady at 20A: 51.0V
        {"timestamp": (base_time + timedelta(seconds=2)).isoformat(), "voltage": 51.0, "current": 20.0, "soc": 79.9, "battery_temperature": 25.1},
        # Step down to 0A: Voltage rises by 1.0V to 52.0V -> R = 1.0V / 20A = 50 mOhm
        {"timestamp": (base_time + timedelta(seconds=3)).isoformat(), "voltage": 52.0, "current": 0.0, "soc": 79.9, "battery_temperature": 25.0},
    ]
    df = pd.DataFrame(records)
    median_r, events = SoHService.estimate_internal_resistance(df)

    assert median_r is not None
    assert 48.0 <= median_r <= 52.0
    assert len(events) == 2


# =========================================================================
# Scenario 4: Invalid/Noisy Transitions Excluded
# =========================================================================
def test_invalid_noisy_transitions_excluded():
    """Verify non-ohmic transitions (e.g. current drops but voltage drops too) are rejected."""
    base_time = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
    records = [
        {"timestamp": base_time.isoformat(), "voltage": 52.0, "current": 0.0},
        # Sensor noise: current spikes to 20A AND voltage rises to 54V (impossible for discharge)
        {"timestamp": (base_time + timedelta(seconds=1)).isoformat(), "voltage": 54.0, "current": 20.0},
    ]
    df = pd.DataFrame(records)
    median_r, events = SoHService.estimate_internal_resistance(df)

    assert median_r is None
    assert len(events) == 0


# =========================================================================
# Scenario 5: Capacity Estimation from Continuous Cycle
# =========================================================================
def test_capacity_estimation_from_cycle():
    """Verify full capacity extrapolation from a 50% SOC discharge cycle delivering 25 Ah -> 50 Ah full."""
    base_time = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
    records = []
    # 50% SOC drop (from 90% to 40%) delivering 25 Ah over 1800 steps
    for i in range(1801):
        frac = i / 1800.0
        records.append({
            "timestamp": (base_time + timedelta(seconds=i)).isoformat(),
            "voltage": 52.0 - frac * 4.0,
            "current": 50.0,  # 50A for 0.5 hour = 25 Ah
            "soc": 90.0 - frac * 50.0,
            "battery_temperature": 25.0 + frac * 5.0,
        })
    df = pd.DataFrame(records)
    est_cap, cycles = SoHService.estimate_capacity_from_cycles(df)

    assert est_cap is not None
    assert 49.0 <= est_cap <= 51.0
    assert len(cycles) >= 1
    assert cycles[0].cycle_type == "discharge"


# =========================================================================
# Scenario 6: Health Classification Boundaries
# =========================================================================
def test_health_classification():
    assert SoHService.classify_health(95.0, "VALIDATED") == "EXCELLENT"
    assert SoHService.classify_health(85.0, "VALIDATED") == "GOOD"
    assert SoHService.classify_health(75.0, "VALIDATED") == "DEGRADED"
    assert SoHService.classify_health(65.0, "VALIDATED") == "REPLACE"
    assert SoHService.classify_health(95.0, "INSUFFICIENT_DATA") == "UNAVAILABLE"
    assert SoHService.classify_health(None, "VALIDATED") == "UNAVAILABLE"


# =========================================================================
# Scenario 7: Remaining Useful Life (RUL) Modeling
# =========================================================================
def test_rul_estimation_insufficient_and_sufficient():
    # Insufficient: fewer than 3 points
    history_few = [
        DegradationTrendPoint(timestamp="2026-01-01", equivalent_full_cycles=10.0, capacity_retention_pct=98.0),
        DegradationTrendPoint(timestamp="2026-01-02", equivalent_full_cycles=20.0, capacity_retention_pct=97.0),
    ]
    rul, conf = SoHService.estimate_rul(history_few, current_cycles=20.0, current_retention_pct=97.0)
    assert rul is None
    assert conf == "UNAVAILABLE"

    # Sufficient: 4 historical points degrading 0.05% per cycle
    # EOL at 80% -> 100% to 80% is 20% loss -> 20 / 0.05 = 400 cycles total
    history_sufficient = [
        DegradationTrendPoint(timestamp="2026-01-01", equivalent_full_cycles=0.0, capacity_retention_pct=100.0),
        DegradationTrendPoint(timestamp="2026-01-10", equivalent_full_cycles=50.0, capacity_retention_pct=97.5),
        DegradationTrendPoint(timestamp="2026-01-20", equivalent_full_cycles=100.0, capacity_retention_pct=95.0),
        DegradationTrendPoint(timestamp="2026-01-30", equivalent_full_cycles=150.0, capacity_retention_pct=92.5),
    ]
    rul_valid, conf_valid = SoHService.estimate_rul(
        history_sufficient,
        current_cycles=150.0,
        current_retention_pct=92.5,
        eol_threshold_pct=80.0,
    )
    assert rul_valid is not None
    # Total EOL is 400 cycles; current is 150 -> remaining ~250 cycles
    assert 240 <= rul_valid <= 260
    assert conf_valid == "MODERATE"


# =========================================================================
# Scenario 8: End-to-End API Integration
# =========================================================================
def test_soh_api_endpoint_empty_and_populated(client, db_session):
    # 1. Unknown / empty vehicle
    res = client.get("/api/v1/analytics/soh/NON_EXISTENT_VEHICLE")
    assert res.status_code == 200
    data = res.json()
    assert data["vehicle_id"] == "NON_EXISTENT_VEHICLE"
    assert data["health_classification"] == "UNAVAILABLE"
    assert data["data_quality_status"] == "INSUFFICIENT_DATA"

    # 2. Vehicle with profile & telemetry
    prof = VehicleProfile(
        vehicle_id="EV-TEST-SOH",
        display_name="Test SOH Vehicle",
        nominal_voltage_v=50.0,
        battery_capacity_kwh=2.5,  # Rated Ah = 2500Wh / 50V = 50 Ah
        minimum_voltage_v=40.0,
        maximum_voltage_v=58.0,
    )
    db_session.add(prof)

    base_time = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    for i in range(1801):
        frac = i / 1800.0
        rec = TelemetryRecord(
            vehicle_id="EV-TEST-SOH",
            timestamp=base_time + timedelta(seconds=i),
            voltage=52.0 - frac * 4.0,
            current=48.0,  # ~24 Ah delivered over 50% SOC drop -> ~48 Ah projected capacity
            instantaneous_power_kw=2.4,
            battery_temperature=30.0,
            soc=90.0 - frac * 50.0,
            speed=30.0,
            data_source="simulator",
        )
        db_session.add(rec)
    db_session.commit()

    res2 = client.get("/api/v1/analytics/soh/EV-TEST-SOH")
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["rated_capacity_ah"] == 50.0
    assert data2["estimated_capacity_ah"] is not None
    assert data2["capacity_retention_pct"] is not None
    assert data2["health_classification"] in ["EXCELLENT", "GOOD"]
    assert data2["discharge_throughput_ah"] > 0

