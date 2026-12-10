"""Predictive & Immediate Safety Alert Engine with hysteresis and deduplication (Section 10)."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.buggy import BatteryProfile, ThermalAlert
from backend.app.prediction.thermal_engine import (
    MultiHorizonPrediction,
    extract_battery_temp_stats,
)

DEDUP_WINDOW_SECONDS = 60


def _create_alert_if_not_duplicate(
    db: Session,
    battery_profile_id: str,
    severity: str,
    alert_type: str,
    trigger_condition: str,
    recommendation: str,
    actual_temperature: Optional[float] = None,
    predicted_temperature: Optional[float] = None,
    forecast_horizon_min: Optional[int] = None,
) -> Optional[ThermalAlert]:
    """Insert alert only if no identical unacknowledged alert was raised within cooldown."""
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=DEDUP_WINDOW_SECONDS)
    existing = db.scalar(
        select(ThermalAlert).where(
            ThermalAlert.battery_profile_id == battery_profile_id,
            ThermalAlert.alert_type == alert_type,
            ThermalAlert.acknowledged == False,  # noqa: E712
            ThermalAlert.timestamp >= cutoff,
        )
    )
    if existing:
        return None

    alert = ThermalAlert(
        battery_profile_id=battery_profile_id,
        severity=severity,
        alert_type=alert_type,
        trigger_condition=trigger_condition,
        actual_temperature=actual_temperature,
        predicted_temperature=predicted_temperature,
        forecast_horizon_min=forecast_horizon_min,
        recommendation=recommendation,
        acknowledged=False,
    )
    db.add(alert)
    return alert


def evaluate_telemetry_and_predictions(
    db: Session,
    profile: BatteryProfile,
    latest_reading: Dict[str, Any],
    prediction: Optional[MultiHorizonPrediction] = None,
    mqtt_connected: bool = True,
    stale_seconds: Optional[float] = None,
) -> List[ThermalAlert]:
    """Run all configured safety and predictive thermal alert checks."""
    created: List[ThermalAlert] = []
    therm = profile.thermal_limits or {}
    elec = profile.electrical_limits or {}

    warn_c = float(therm.get("warning_temp_c") or 45.0)
    crit_c = float(therm.get("critical_temp_c") or 55.0)
    max_delta_c = float(therm.get("max_sensor_delta_c") or 8.0)
    max_peak_a = float(elec.get("max_peak_discharge_a") or 150.0)
    max_power_kw = float(elec.get("max_discharge_power_kw") or 50.0)

    max_temp, _, sensor_delta, sensor_cnt = extract_battery_temp_stats(latest_reading.get("battery_temperatures"))

    # 1. MQTT disconnection / stale telemetry (never appear SAFE when disconnected!)
    if not mqtt_connected:
        a = _create_alert_if_not_duplicate(
            db, profile.id, "warning", "mqtt_disconnected",
            "Live MQTT broker connection is disconnected.",
            "Verify HiveMQ credentials, TLS port 8883, and ESP32 Wi-Fi connectivity.",
        )
        if a:
            created.append(a)

    if stale_seconds is not None and stale_seconds > 30.0:
        a = _create_alert_if_not_duplicate(
            db, profile.id, "warning", "stale_telemetry",
            f"Telemetry stream stale ({stale_seconds:.0f}s since last reading).",
            "Do not treat stale pack state as SAFE. Check ESP32 publish cadence.",
            actual_temperature=max_temp,
        )
        if a:
            created.append(a)

    # 2. Missing battery temperature sensor (never substitute motor/controller temp!)
    if sensor_cnt == 0:
        a = _create_alert_if_not_duplicate(
            db, profile.id, "warning", "missing_temp_sensor",
            "No battery temperature sensors reported (motor/controller temps cannot replace battery sensors).",
            "Map and connect bajacar/motor/battery_temp sensors before relying on thermal predictions.",
        )
        if a:
            created.append(a)
    else:
        # 3. Sensor delta & immediate critical temperature
        if sensor_delta is not None and sensor_delta > max_delta_c:
            a = _create_alert_if_not_duplicate(
                db, profile.id, "warning", "sensor_delta_exceeded",
                f"Battery sensor temperature spread {sensor_delta:.1f}°C exceeds {max_delta_c:.1f}°C limit.",
                "Inspect cell balancing, cooling airflow distribution, and thermistor contact.",
                actual_temperature=max_temp,
            )
            if a:
                created.append(a)

        if max_temp is not None and max_temp >= crit_c:
            a = _create_alert_if_not_duplicate(
                db, profile.id, "critical", "immediate_critical",
                f"Immediate safety threshold breached: actual {max_temp:.1f}°C >= critical {crit_c:.1f}°C.",
                "Stop buggy immediately, cut traction discharge, and allow pack cooling.",
                actual_temperature=max_temp,
            )
            if a:
                created.append(a)
        elif max_temp is not None and max_temp >= warn_c:
            a = _create_alert_if_not_duplicate(
                db, profile.id, "warning", "immediate_warning",
                f"Actual battery temperature {max_temp:.1f}°C reached warning limit {warn_c:.1f}°C.",
                "Reduce throttle / discharge current according to safe current recommendation.",
                actual_temperature=max_temp,
            )
            if a:
                created.append(a)

    # 4. Electrical limits
    curr = latest_reading.get("current")
    if curr is not None and abs(float(curr)) > max_peak_a:
        a = _create_alert_if_not_duplicate(
            db, profile.id, "critical", "high_current",
            f"Current {abs(float(curr)):.1f} A exceeded peak limit {max_peak_a:.1f} A.",
            "Reduce discharge load immediately to prevent cell overheating and voltage sag.",
            actual_temperature=max_temp,
        )
        if a:
            created.append(a)

    pwr = latest_reading.get("power")
    if pwr is not None and abs(float(pwr)) > max_power_kw:
        a = _create_alert_if_not_duplicate(
            db, profile.id, "warning", "excessive_power",
            f"Power demand {abs(float(pwr)):.2f} kW exceeded limit {max_power_kw:.2f} kW.",
            "Limit peak power output on motor controller.",
            actual_temperature=max_temp,
        )
        if a:
            created.append(a)

    # 5. Predictive alerts across 5/10/15/20m
    if prediction and prediction.prediction_available:
        if prediction.temp_rise_rate_c_per_min is not None and prediction.temp_rise_rate_c_per_min >= 1.5:
            a = _create_alert_if_not_duplicate(
                db, profile.id, "warning", "rapid_temp_rise",
                f"Rapid thermal rise detected ({prediction.temp_rise_rate_c_per_min:.2f} °C/min).",
                "Reduce discharge current and monitor cooling airflow.",
                actual_temperature=prediction.current_temperature,
                predicted_temperature=prediction.predicted_10m,
                forecast_horizon_min=10,
            )
            if a:
                created.append(a)

        for horizon, pred_t in (
            (5, prediction.predicted_5m),
            (10, prediction.predicted_10m),
            (15, prediction.predicted_15m),
            (20, prediction.predicted_20m),
        ):
            if pred_t is None:
                continue
            if pred_t >= crit_c:
                a = _create_alert_if_not_duplicate(
                    db, profile.id, "critical", "predictive_critical",
                    f"Battery predicted to reach critical {pred_t:.1f}°C (>= {crit_c:.1f}°C) within {horizon} min.",
                    "Immediately reduce discharge current to recommended safe current.",
                    actual_temperature=prediction.current_temperature,
                    predicted_temperature=pred_t,
                    forecast_horizon_min=horizon,
                )
                if a:
                    created.append(a)
                break
            elif pred_t >= warn_c:
                a = _create_alert_if_not_duplicate(
                    db, profile.id, "warning", "predictive_warning",
                    f"Battery predicted to reach warning {pred_t:.1f}°C (>= {warn_c:.1f}°C) within {horizon} min.",
                    "Follow safe discharge current recommendation to avoid thermal limit.",
                    actual_temperature=prediction.current_temperature,
                    predicted_temperature=pred_t,
                    forecast_horizon_min=horizon,
                )
                if a:
                    created.append(a)
                break
    elif prediction and not prediction.prediction_available:
        a = _create_alert_if_not_duplicate(
            db, profile.id, "warning", "prediction_unavailable",
            prediction.reason or "Thermal prediction unavailable.",
            "Restore required battery temperature sensors or upload sufficient telemetry.",
            actual_temperature=max_temp,
        )
        if a:
            created.append(a)

    if created:
        db.commit()
    return created
