"""Deterministic Engineering Tools for the Autonomous Pit-Crew Thermal Triage Agent.

Every sensor inspection, root-cause heuristic, physics simulation, and safe-current
sweep executes deterministically in Python so the agent never invents safety numbers.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.buggy import (
    BatteryProfile,
    BatteryTelemetry,
    PredictionRecord,
    ThermalAlert,
)
from backend.app.prediction.thermal_engine import (
    HORIZONS_MINUTES,
    extract_battery_temp_stats,
    resolve_thermal_params,
    simulate_physics_temperature,
)
from backend.app.thermal.current_recommender import recommend_safe_discharge_current


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def fetch_telemetry_window(
    db: Session,
    profile: BatteryProfile,
    window_minutes: int = 15,
    mqtt_status: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Tool: Retrieve recent telemetry observations, freshness, and sensor availability."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=max(1, window_minutes))
    rows = list(
        db.scalars(
            select(BatteryTelemetry)
            .where(
                BatteryTelemetry.battery_profile_id == profile.id,
                BatteryTelemetry.timestamp >= cutoff,
            )
            .order_by(BatteryTelemetry.timestamp.asc())
        ).all()
    )
    if not rows:
        rows = list(
            db.scalars(
                select(BatteryTelemetry)
                .where(BatteryTelemetry.battery_profile_id == profile.id)
                .order_by(BatteryTelemetry.timestamp.desc())
                .limit(20)
            ).all()
        )
        rows.reverse()

    samples: List[Dict[str, Any]] = []
    for r in rows:
        max_t, avg_t, delta_t, cnt = extract_battery_temp_stats(r.battery_temperatures)
        samples.append(
            {
                "timestamp": r.timestamp.isoformat(),
                "voltage": r.voltage,
                "current": r.current,
                "power": r.power,
                "soc": r.soc,
                "max_temp": max_t,
                "avg_temp": avg_t,
                "sensor_delta_c": delta_t,
                "sensor_count": cnt,
                "battery_temperatures": r.battery_temperatures or {},
                "ambient_temperature": r.ambient_temperature,
                "motor_temperature": r.motor_temperature,
                "controller_temperature": r.controller_temperature,
                "speed": r.speed,
                "rpm": r.rpm,
                "source": r.source,
            }
        )

    latest = samples[-1] if samples else None
    stale_seconds: Optional[float] = None
    if rows:
        latest_ts = rows[-1].timestamp
        if latest_ts.tzinfo is None:
            latest_ts = latest_ts.replace(tzinfo=timezone.utc)
        stale_seconds = round(max(0.0, (datetime.now(timezone.utc) - latest_ts).total_seconds()), 1)

    return {
        "sample_count": len(samples),
        "window_minutes": window_minutes,
        "stale_seconds": stale_seconds,
        "mqtt_connected": bool((mqtt_status or {}).get("connected", False)),
        "mqtt_state": (mqtt_status or {}).get("status", "unknown"),
        "latest": latest,
        "samples": samples,
    }


def fetch_active_alerts(
    db: Session,
    profile_id: str,
    target_alert_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Tool: Fetch unacknowledged alerts (plus target alert if specified) to correlate incidents."""
    rows = list(
        db.scalars(
            select(ThermalAlert)
            .where(
                ThermalAlert.battery_profile_id == profile_id,
                ThermalAlert.acknowledged == False,  # noqa: E712
            )
            .order_by(ThermalAlert.timestamp.desc())
            .limit(20)
        ).all()
    )
    if target_alert_id and not any(a.id == target_alert_id for a in rows):
        target = db.scalar(select(ThermalAlert).where(ThermalAlert.id == target_alert_id))
        if target:
            rows.insert(0, target)

    return [
        {
            "id": a.id,
            "severity": a.severity,
            "alert_type": a.alert_type,
            "trigger_condition": a.trigger_condition,
            "actual_temperature": a.actual_temperature,
            "predicted_temperature": a.predicted_temperature,
            "forecast_horizon_min": a.forecast_horizon_min,
            "recommendation": a.recommendation,
            "acknowledged": a.acknowledged,
            "timestamp": a.timestamp.isoformat(),
        }
        for a in rows
    ]


def fetch_latest_prediction_record(db: Session, profile_id: str) -> Optional[Dict[str, Any]]:
    """Tool: Load latest stored PredictionRecord for forecast context."""
    row = db.scalar(
        select(PredictionRecord)
        .where(PredictionRecord.battery_profile_id == profile_id)
        .order_by(PredictionRecord.timestamp.desc())
    )
    if not row:
        return None
    return {
        "timestamp": row.timestamp.isoformat(),
        "current_temperature": row.current_temperature,
        "predicted_5m": row.predicted_5m,
        "predicted_10m": row.predicted_10m,
        "predicted_15m": row.predicted_15m,
        "predicted_20m": row.predicted_20m,
        "predicted_peak_20m": row.predicted_peak_20m,
        "temp_rise_rate_c_per_min": row.temp_rise_rate_c_per_min,
        "time_to_warning_min": row.time_to_warning_min,
        "time_to_critical_min": row.time_to_critical_min,
        "confidence": row.confidence,
        "model_version": row.model_version,
    }


def analyze_root_cause_signals(
    profile: BatteryProfile,
    telemetry_ctx: Dict[str, Any],
    alerts: List[Dict[str, Any]],
    prediction: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Tool: Cross-check electrical power, cooling airflow, and sensor deltas to classify root cause."""
    therm = profile.thermal_limits or {}
    elec = profile.electrical_limits or {}
    warn_c = float(therm.get("warning_temp_c") or 45.0)
    crit_c = float(therm.get("critical_temp_c") or 55.0)
    max_delta_c = float(therm.get("max_sensor_delta_c") or 8.0)
    max_cont_a = float(elec.get("max_continuous_discharge_a") or 100.0)

    samples = telemetry_ctx.get("samples") or []
    latest = telemetry_ctx.get("latest")
    stale_sec = telemetry_ctx.get("stale_seconds")
    alert_types = {a["alert_type"] for a in alerts}

    if not samples or latest is None:
        return {
            "root_cause": "telemetry_gap",
            "severity": "warning",
            "evidence": ["No live telemetry observations found for this battery profile."],
            "metrics_snapshot": {},
        }

    currents = [abs(float(s["current"])) for s in samples if s.get("current") is not None]
    temps = [float(s["max_temp"]) for s in samples if s.get("max_temp") is not None]
    deltas = [float(s["sensor_delta_c"]) for s in samples if s.get("sensor_delta_c") is not None]
    speeds = [float(s["speed"]) for s in samples if s.get("speed") is not None]

    avg_curr = round(float(np.mean(currents)), 2) if currents else None
    peak_curr = round(float(np.max(currents)), 2) if currents else None
    max_temp = latest.get("max_temp")
    latest_delta = latest.get("sensor_delta_c")
    avg_speed = round(float(np.mean(speeds)), 1) if speeds else None

    temp_slope = None
    if len(temps) >= 2:
        temp_slope = round(temps[-1] - temps[0], 2)

    evidence: List[str] = []
    if (stale_sec is not None and stale_sec > 30.0) or "stale_telemetry" in alert_types:
        evidence.append(f"Telemetry age is {stale_sec}s (>30s freshness threshold).")
        if not telemetry_ctx.get("mqtt_connected") and latest.get("source") == "mqtt":
            evidence.append(f"MQTT status is '{telemetry_ctx.get('mqtt_state')}'.")
        if max_temp is None:
            return {
                "root_cause": "telemetry_gap",
                "severity": "warning",
                "evidence": evidence,
                "metrics_snapshot": {"stale_seconds": stale_sec, "avg_current_a": avg_curr},
            }

    if max_temp is None or "missing_battery_temp_sensor" in alert_types:
        evidence.append("No battery pack temperature sensor reading available (motor/controller temp excluded).")
        return {
            "root_cause": "telemetry_gap",
            "severity": "warning",
            "evidence": evidence,
            "metrics_snapshot": {"avg_current_a": avg_curr, "peak_current_a": peak_curr},
        }

    # Check sensor divergence / wiring fault BEFORE assuming pack-wide runaway
    low_or_moderate_load = avg_curr is None or avg_curr < (0.65 * max_cont_a)
    sensor_fault_signal = (
        (latest_delta is not None and latest_delta > max_delta_c)
        or (deltas and max(deltas) > max_delta_c)
        or "excessive_sensor_delta" in alert_types
    )
    if sensor_fault_signal and low_or_moderate_load:
        evidence.append(
            f"Inter-sensor spread reached {max(deltas) if deltas else latest_delta}°C "
            f"(limit {max_delta_c}°C) under moderate load (avg {avg_curr} A vs {max_cont_a} A max)."
        )
        evidence.append("Consistent with thermistor drift, loose harness contact, or localized hot-spot wiring issue.")
        return {
            "root_cause": "sensor_fault",
            "severity": "critical" if max_temp >= crit_c else "warning",
            "evidence": evidence,
            "metrics_snapshot": {
                "max_temp_c": max_temp,
                "sensor_delta_c": latest_delta,
                "avg_current_a": avg_curr,
            },
        }

    # Electrical I^2*R heating check
    high_elec_load = (
        (avg_curr is not None and avg_curr >= 0.65 * max_cont_a)
        or (peak_curr is not None and peak_curr >= 0.85 * max_cont_a)
        or "high_current" in alert_types
        or "excessive_power" in alert_types
    )
    heating_rising = (
        max_temp >= warn_c
        or (prediction and (prediction.get("predicted_10m") or 0) >= warn_c)
        or (temp_slope is not None and temp_slope >= 1.5)
    )

    if high_elec_load and heating_rising:
        evidence.append(
            f"Sustained electrical demand (avg {avg_curr} A, peak {peak_curr} A vs {max_cont_a} A continuous rating) "
            f"driving I²R Joule heating."
        )
        if temp_slope is not None:
            evidence.append(f"Window temperature delta is +{temp_slope}°C reaching {max_temp}°C (warn {warn_c}°C).")
        sev = "critical" if (max_temp >= crit_c or (prediction and (prediction.get("predicted_20m") or 0) >= crit_c)) else "warning"
        return {
            "root_cause": "electrical_heating",
            "severity": sev,
            "evidence": evidence,
            "metrics_snapshot": {
                "max_temp_c": max_temp,
                "avg_current_a": avg_curr,
                "peak_current_a": peak_curr,
                "window_delta_c": temp_slope,
            },
        }

    # Cooling / airflow bottleneck check (heating without high continuous current)
    if heating_rising and not high_elec_load:
        evidence.append(
            f"Pack temperature is elevated ({max_temp}°C) despite moderate average current ({avg_curr} A)."
        )
        if avg_speed is not None and avg_speed < 15.0:
            evidence.append(f"Low vehicle speed ({avg_speed} km/h avg) reduces ram-air pack cooling.")
        sev = "critical" if max_temp >= crit_c else "warning"
        return {
            "root_cause": "cooling_bottleneck",
            "severity": sev,
            "evidence": evidence,
            "metrics_snapshot": {
                "max_temp_c": max_temp,
                "avg_current_a": avg_curr,
                "avg_speed_kmh": avg_speed,
                "window_delta_c": temp_slope,
            },
        }

    evidence.append(
        f"Pack at {max_temp}°C (<{warn_c}°C warning), avg load {avg_curr} A, all telemetry checks nominal."
    )
    return {
        "root_cause": "nominal",
        "severity": "info",
        "evidence": evidence,
        "metrics_snapshot": {
            "max_temp_c": max_temp,
            "avg_current_a": avg_curr,
            "sensor_delta_c": latest_delta,
        },
    }


def run_what_if_current_sweep(
    profile: BatteryProfile,
    latest: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Tool: Simulate 5/10/15/20-minute pack thermal trajectories across candidate current caps."""
    if not latest or latest.get("max_temp") is None or latest.get("current") is None:
        return {
            "available": False,
            "safe_current_recommendation": None,
            "scenarios": [],
            "reason": "Current sweep unavailable: missing live battery temperature or current reading.",
        }

    max_temp = float(latest["max_temp"])
    current_a = abs(float(latest["current"]))
    ambient_c = float(latest["ambient_temperature"]) if latest.get("ambient_temperature") is not None else 25.0
    voltage_v = float(latest["voltage"]) if latest.get("voltage") is not None else float(profile.nominal_voltage)

    rec = recommend_safe_discharge_current(
        current_temp_c=max_temp,
        latest_current_a=current_a,
        ambient_temp_c=ambient_c,
        latest_voltage_v=voltage_v,
        electrical_limits=profile.electrical_limits,
        thermal_limits=profile.thermal_limits,
        thermal_model_params=profile.thermal_model_params,
        horizon_minutes=10,
    )

    r_int, c_th, h_cool, is_calibrated = resolve_thermal_params(profile.thermal_model_params)
    elec = profile.electrical_limits or {}
    max_cont_a = float(elec.get("max_continuous_discharge_a") or 100.0)

    candidates = [
        ("Present Load", round(current_a, 1)),
    ]
    if rec.available and rec.recommended_max_current_a is not None:
        candidates.append(("Safe Max Cap", round(rec.recommended_max_current_a, 1)))
    candidates.extend(
        [
            ("80% Load Step-Down", round(min(max_cont_a, current_a * 0.8), 1)),
            ("Cool-Down Cruise (50%)", round(min(max_cont_a, max(10.0, current_a * 0.5)), 1)),
        ]
    )

    # Deduplicate same current values while preserving priority labels
    seen_amps = set()
    scenarios: List[Dict[str, Any]] = []
    warn_c = float((profile.thermal_limits or {}).get("warning_temp_c") or 45.0)
    crit_c = float((profile.thermal_limits or {}).get("critical_temp_c") or 55.0)

    for label, amps in candidates:
        if amps in seen_amps:
            continue
        seen_amps.add(amps)
        horizons = {
            f"t_{m}m": simulate_physics_temperature(
                current_temp_c=max_temp,
                current_a=amps,
                ambient_temp_c=ambient_c,
                horizon_minutes=m,
                internal_resistance_ohm=r_int,
                thermal_mass_j_per_k=c_th,
                cooling_coeff_w_per_k=h_cool,
            )
            for m in HORIZONS_MINUTES
        }
        peak_20m = max(horizons.values())
        status = "critical" if peak_20m >= crit_c else ("warning" if peak_20m >= warn_c else "safe")
        scenarios.append(
            {
                "label": label,
                "current_a": amps,
                **horizons,
                "peak_20m_c": peak_20m,
                "status": status,
            }
        )

    return {
        "available": True,
        "calibrated_model": is_calibrated,
        "safe_current_recommendation": rec.to_dict(),
        "scenarios": scenarios,
        "reason": None,
    }


def make_trace_entry(step: str, tool: str, summary: str, payload: Any = None) -> Dict[str, Any]:
    """Build structured trace log entry for UI/auditability."""
    return {
        "step": step,
        "tool": tool,
        "timestamp": _utc_iso(),
        "summary": summary,
        "data": payload if payload is not None else {},
    }
