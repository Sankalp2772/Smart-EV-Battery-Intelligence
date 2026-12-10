"""Physics- and model-informed BMS safe power limit estimation.

Computes the maximum safe discharge/charge power (kW / W) and current (A)
that the Battery Management System (BMS) should enforce under current driving
loads so pack temperature stays below the configured thermal limit.
"""

from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Union
import numpy as np
import pandas as pd

from ml.validation import prepare_telemetry_dataframe
from ml.features import compute_causal_features
from ml.forecasting import TemperatureForecaster


@dataclass
class BmsPowerLimitResult:
    """Structured BMS thermal derating & safe power recommendation."""

    is_available: bool
    recommended_max_power_kw: float
    recommended_max_power_w: float
    recommended_max_current_a: float
    rated_max_power_kw: float
    current_power_kw: float
    current_power_w: float
    current_temperature_c: float
    predicted_temperature_c: float
    temp_limit_c: float
    temp_critical_c: float
    thermal_headroom_c: float
    derating_required: bool
    derating_percent: float
    status: str  # "OPTIMAL", "CAUTION", "DERATE_REQUIRED", "CRITICAL_THROTTLE"
    method: str
    explanation: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _resolve_rated_power_kw(
    latest_voltage: float,
    nominal_voltage_v: Optional[float],
    max_discharge_current_a: Optional[float],
) -> float:
    """Determine pack continuous power ceiling from profile specs or voltage class."""
    v_nom = nominal_voltage_v if nominal_voltage_v and nominal_voltage_v > 0 else latest_voltage
    if max_discharge_current_a and max_discharge_current_a > 0:
        return round((v_nom * max_discharge_current_a) / 1000.0, 3)
    # Conservative fallback by pack architecture (48V/60V light EV vs 400V passenger EV)
    return 60.0 if v_nom >= 150.0 else 3.5


def _sweep_forecaster_safe_power(
    df_clean: pd.DataFrame,
    forecaster: Optional[TemperatureForecaster],
    rated_max_kw: float,
    latest_voltage: float,
    temp_limit_c: float,
) -> tuple[float, Optional[float]]:
    """
    Evaluate TemperatureForecaster across candidate power levels [0, rated_max_kw].
    Returns (model_safe_power_kw, predicted_temp_at_current_power).
    """
    if (
        forecaster is None
        or not forecaster.is_fitted
        or forecaster.pipeline is None
        or len(df_clean) < 5
    ):
        return rated_max_kw, None

    df_feat = compute_causal_features(df_clean)
    features_available = [c for c in forecaster.FEATURE_COLS if c in df_feat.columns]
    if not features_available:
        return rated_max_kw, None

    base_row = df_feat[features_available].iloc[[-1]].copy()
    predicted_current = float(forecaster.pipeline.predict(base_row)[0])

    # Only use model sweep if power/current sensitivity behaves monotonically (heating with load)
    test_zero = base_row.copy()
    if "instantaneous_power_kw" in test_zero.columns:
        test_zero["instantaneous_power_kw"] = 0.0
    if "current" in test_zero.columns:
        test_zero["current"] = 0.0

    test_max = base_row.copy()
    if "instantaneous_power_kw" in test_max.columns:
        test_max["instantaneous_power_kw"] = rated_max_kw
    if "current" in test_max.columns:
        test_max["current"] = (rated_max_kw * 1000.0) / max(latest_voltage, 1.0)

    pred_zero = float(forecaster.pipeline.predict(test_zero)[0])
    pred_max = float(forecaster.pipeline.predict(test_max)[0])

    # If the fitted Ridge model predicts cooling at high power (e.g. from synthetic idle artifacts),
    # let physics-based thermal guard govern the power limit rather than inverting physics.
    if pred_max <= pred_zero + 0.02:
        return rated_max_kw, predicted_current

    if pred_max <= temp_limit_c:
        return rated_max_kw, predicted_current

    if pred_zero >= temp_limit_c:
        return 0.0, predicted_current

    # Binary search / grid sweep for highest P where T_pred(P) <= temp_limit_c
    candidates = np.linspace(0.0, rated_max_kw, 41)
    safe_kw = 0.0
    for p_kw in candidates:
        row = base_row.copy()
        if "instantaneous_power_kw" in row.columns:
            row["instantaneous_power_kw"] = float(p_kw)
        if "current" in row.columns:
            row["current"] = float((p_kw * 1000.0) / max(latest_voltage, 1.0))
        pred_t = float(forecaster.pipeline.predict(row)[0])
        if pred_t <= temp_limit_c:
            safe_kw = float(p_kw)
        else:
            break

    return safe_kw, predicted_current


def calculate_bms_power_limit(
    telemetry_history: Union[List[Dict[str, Any]], pd.DataFrame],
    forecaster: Optional[TemperatureForecaster] = None,
    nominal_voltage_v: Optional[float] = None,
    max_discharge_current_a: Optional[float] = None,
    temp_warning_c: Optional[float] = None,
    temp_critical_c: Optional[float] = None,
    target_temp_limit_c: Optional[float] = None,
) -> BmsPowerLimitResult:
    """
    Calculate the recommended BMS power cap (kW / W) to prevent breaching thermal limits.

    Combines:
    1. Configured pack electrical ceiling (nominal_voltage_v * max_discharge_current_a).
    2. Causal Ridge temperature forecaster sensitivity sweep across load power levels.
    3. Physics-informed thermal headroom & heating rate (dT/dt) guard.
    """
    df_clean, _ = prepare_telemetry_dataframe(telemetry_history, min_records=1)
    if df_clean.empty:
        raise ValueError("Cannot compute BMS power limit without valid telemetry records.")

    latest = df_clean.iloc[-1]
    latest_voltage = float(latest["voltage"])
    latest_current = float(latest["current"])
    latest_power_kw = abs(float(latest["instantaneous_power_kw"]))
    current_temp = float(latest["battery_temperature"])

    warn_c = float(temp_warning_c) if temp_warning_c is not None else 45.0
    crit_c = float(temp_critical_c) if temp_critical_c is not None else max(warn_c + 10.0, 55.0)
    limit_c = float(target_temp_limit_c) if target_temp_limit_c is not None else warn_c

    rated_max_kw = _resolve_rated_power_kw(
        latest_voltage=latest_voltage,
        nominal_voltage_v=nominal_voltage_v,
        max_discharge_current_a=max_discharge_current_a,
    )

    # Recent thermal rate of change (°C/s)
    temp_rate_c_per_s = 0.0
    if len(df_clean) >= 2:
        dt = (df_clean["timestamp"].iloc[-1] - df_clean["timestamp"].iloc[0]).total_seconds()
        if dt > 0:
            # Use trailing up to 5 samples for responsive slope
            tail = df_clean.tail(min(5, len(df_clean)))
            tail_dt = (tail["timestamp"].iloc[-1] - tail["timestamp"].iloc[0]).total_seconds()
            if tail_dt > 0:
                temp_rate_c_per_s = max(
                    0.0,
                    float(tail["battery_temperature"].iloc[-1] - tail["battery_temperature"].iloc[0]) / tail_dt,
                )

    # 1. Forecaster power sweep
    model_safe_kw, model_pred_temp = _sweep_forecaster_safe_power(
        df_clean=df_clean,
        forecaster=forecaster,
        rated_max_kw=rated_max_kw,
        latest_voltage=latest_voltage,
        temp_limit_c=limit_c,
    )

    predicted_temp = (
        round(model_pred_temp, 2)
        if model_pred_temp is not None
        else round(current_temp + temp_rate_c_per_s * 10.0, 2)
    )

    # 2. Physics thermal headroom derating guard
    headroom_c = limit_c - current_temp
    projected_headroom_c = limit_c - predicted_temp
    effective_headroom = min(headroom_c, projected_headroom_c)

    if current_temp >= crit_c:
        physics_safe_kw = 0.0
    elif effective_headroom <= 0.0:
        # At or beyond warning limit: hold at low trickle / limp-home (15% of rated)
        physics_safe_kw = round(rated_max_kw * 0.15, 3)
    elif effective_headroom < 10.0:
        # Smooth proportional derating from 100% at 10°C headroom down to 20% near limit
        factor = 0.20 + 0.80 * (effective_headroom / 10.0)
        # Penalize further if actively heating fast (> 0.05 °C/s)
        if temp_rate_c_per_s > 0.05:
            rate_penalty = max(0.5, 1.0 - (temp_rate_c_per_s * 2.0))
            factor *= rate_penalty
        physics_safe_kw = round(rated_max_kw * min(1.0, max(0.15, factor)), 3)
    else:
        physics_safe_kw = rated_max_kw

    # Take the conservative bound between ML model sweep and physics headroom guard
    recommended_kw = round(min(rated_max_kw, model_safe_kw, physics_safe_kw), 3)
    recommended_w = round(recommended_kw * 1000.0, 1)
    recommended_current_a = round((recommended_kw * 1000.0) / max(latest_voltage, 1.0), 1)

    derating_percent = (
        round(max(0.0, (1.0 - (recommended_kw / rated_max_kw)) * 100.0), 1)
        if rated_max_kw > 0
        else 0.0
    )
    derating_required = (latest_power_kw > recommended_kw + 0.05) or (derating_percent >= 5.0)

    if current_temp >= crit_c or recommended_kw == 0.0:
        status = "CRITICAL_THROTTLE"
        explanation = (
            f"Critical thermal boundary reached ({current_temp:.1f}°C vs {crit_c:.1f}°C cutoff). "
            f"BMS must immediately cut traction load to 0.00 kW until pack cools."
        )
    elif effective_headroom <= 0.0 or latest_power_kw > recommended_kw + 0.05:
        status = "DERATE_REQUIRED"
        explanation = (
            f"Current draw ({latest_power_kw:.2f} kW) risks exceeding {limit_c:.1f}°C limit "
            f"(projected {predicted_temp:.1f}°C). Cap BMS output at {recommended_kw:.2f} kW "
            f"({recommended_current_a:.1f} A) — {derating_percent:.0f}% derate."
        )
    elif derating_percent >= 5.0:
        status = "CAUTION"
        explanation = (
            f"Thermal headroom is narrowing ({headroom_c:.1f}°C below {limit_c:.1f}°C limit). "
            f"Pre-emptive BMS ceiling recommended at {recommended_kw:.2f} kW ({recommended_current_a:.1f} A)."
        )
    else:
        status = "OPTIMAL"
        explanation = (
            f"Ample thermal margin ({headroom_c:.1f}°C below {limit_c:.1f}°C limit). "
            f"Full rated output up to {recommended_kw:.2f} kW ({recommended_current_a:.1f} A) is safe."
        )

    method = (
        "ridge_thermal_sweep_plus_headroom_guard"
        if model_pred_temp is not None
        else "physics_thermal_headroom_guard"
    )

    return BmsPowerLimitResult(
        is_available=True,
        recommended_max_power_kw=recommended_kw,
        recommended_max_power_w=recommended_w,
        recommended_max_current_a=recommended_current_a,
        rated_max_power_kw=round(rated_max_kw, 3),
        current_power_kw=round(latest_power_kw, 3),
        current_power_w=round(latest_power_kw * 1000.0, 1),
        current_temperature_c=round(current_temp, 2),
        predicted_temperature_c=round(predicted_temp, 2),
        temp_limit_c=round(limit_c, 1),
        temp_critical_c=round(crit_c, 1),
        thermal_headroom_c=round(headroom_c, 2),
        derating_required=derating_required,
        derating_percent=derating_percent,
        status=status,
        method=method,
        explanation=explanation,
    )
