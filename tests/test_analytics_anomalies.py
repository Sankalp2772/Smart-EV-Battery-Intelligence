"""Automated tests for battery anomaly and safety fault detection."""

from datetime import datetime, timezone, timedelta
import pandas as pd
import pytest

from ml.anomalies import (
    ThresholdConfig,
    detect_threshold_anomalies,
    scan_telemetry_for_anomalies,
    BatteryAnomalyDetector,
)
from simulator.generator import TelemetryGenerator


def test_detect_critical_over_temperature(valid_telemetry_payload):
    """Detect critical thermal threshold breach (>= 55°C) as a fault."""
    rec = valid_telemetry_payload.copy()
    rec["battery_temperature"] = 58.0  # Critical breach

    df = pd.DataFrame([rec])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    anomalies = detect_threshold_anomalies(df)

    assert len(anomalies) >= 1
    over_temp = next(a for a in anomalies if a.signal == "battery_temperature")
    assert over_temp.severity == "critical"
    assert over_temp.is_fault is True
    assert "critical threshold" in over_temp.reason


def test_detect_voltage_faults(valid_telemetry_payload):
    """Detect under-voltage (< 280V) and over-voltage (> 430V) safety trips."""
    t0 = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)
    r_under = valid_telemetry_payload.copy()
    r_under["timestamp"] = t0.isoformat()
    r_under["voltage"] = 275.0  # Under-voltage fault

    r_over = valid_telemetry_payload.copy()
    r_over["timestamp"] = (t0 + timedelta(seconds=1)).isoformat()
    r_over["voltage"] = 435.0  # Over-voltage fault

    df = pd.DataFrame([r_under, r_over])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    anomalies = detect_threshold_anomalies(df)

    volt_anomalies = [a for a in anomalies if a.signal == "voltage"]
    assert len(volt_anomalies) == 2
    assert all(a.is_fault is True for a in volt_anomalies)
    assert all(a.severity == "critical" for a in volt_anomalies)


def test_detect_current_excursions(valid_telemetry_payload):
    """Detect excessive discharge and excessive charging currents."""
    t0 = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)
    r_disch = valid_telemetry_payload.copy()
    r_disch["timestamp"] = t0.isoformat()
    r_disch["current"] = 320.0  # Exceeds 300A limit

    r_chg = valid_telemetry_payload.copy()
    r_chg["timestamp"] = (t0 + timedelta(seconds=1)).isoformat()
    r_chg["current"] = -135.0  # Exceeds -120A charging limit

    df = pd.DataFrame([r_disch, r_chg])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    anomalies = detect_threshold_anomalies(df)

    curr_anomalies = [a for a in anomalies if a.signal == "current"]
    assert len(curr_anomalies) == 2
    assert all(a.severity == "high" for a in curr_anomalies)


def test_detect_rapid_temperature_rate(valid_telemetry_payload):
    """Detect rapid thermal spike exceeding 0.5 °C/s."""
    t0 = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)
    r1 = valid_telemetry_payload.copy()
    r1["timestamp"] = t0.isoformat()
    r1["battery_temperature"] = 30.0

    r2 = valid_telemetry_payload.copy()
    r2["timestamp"] = (t0 + timedelta(seconds=1)).isoformat()
    r2["battery_temperature"] = 31.0  # 1.0 °C / s increase (> 0.5 °C/s threshold)

    df = pd.DataFrame([r1, r2])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    anomalies = detect_threshold_anomalies(df)

    rate_anomalies = [a for a in anomalies if a.signal == "temp_rate_deg_per_s"]
    assert len(rate_anomalies) == 1
    assert rate_anomalies[0].severity == "high"


def test_scan_nominal_telemetry_is_clean():
    """Verify clean simulated telemetry produces no false positive threshold faults."""
    gen = TelemetryGenerator(vehicle_id="CLEAN-EV-001", random_seed=42)
    records = gen.generate_batch(count=30, interval_seconds=1.0)

    result = scan_telemetry_for_anomalies(records)
    assert result["total_records_scanned"] == 30
    assert result["fault_count"] == 0
    assert result["is_clean"] is True


def test_isolation_forest_detector_fit_and_predict():
    """Verify Isolation Forest detector fits nominal data and flags anomalous outlier."""
    gen = TelemetryGenerator(vehicle_id="TRAIN-EV-001", random_seed=123)
    train_records = gen.generate_batch(count=60, interval_seconds=1.0)
    df_train = pd.DataFrame(train_records)
    df_train["timestamp"] = pd.to_datetime(df_train["timestamp"])
    df_train["instantaneous_power_kw"] = (df_train["voltage"] * df_train["current"]) / 1000.0

    detector = BatteryAnomalyDetector(contamination=0.1, random_state=42)
    detector.fit(df_train)
    assert detector.is_fitted is True

    # Construct extreme multivariate outlier
    outlier = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "voltage": 290.0,
        "current": 295.0,
        "battery_temperature": 52.0,
        "instantaneous_power_kw": (290.0 * 295.0) / 1000.0,
        "soc": 10.0,
        "speed": 120.0,
    }
    df_test = pd.DataFrame([outlier])
    df_test["timestamp"] = pd.to_datetime(df_test["timestamp"])

    preds = detector.predict_anomalies(df_test)
    assert len(preds) == 1
    assert preds[0].detection_method == "isolation_forest"
