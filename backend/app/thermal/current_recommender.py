"""Dynamic Safe Current Recommendation Engine (Section 11).

Simulates candidate discharge currents through the thermal model with uncertainty
margins and enforces battery, BMS, and controller electrical limits.
"""

from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional
import numpy as np

from backend.app.prediction.thermal_engine import (
    resolve_thermal_params,
    simulate_physics_temperature,
)


@dataclass
class SafeCurrentRecommendation:
    available: bool
    current_battery_current_a: Optional[float]
    recommended_max_current_a: Optional[float]
    required_reduction_a: Optional[float]
    predicted_temp_at_current_a: Optional[float]
    predicted_temp_at_recommended_c: Optional[float]
    safety_target_temp_c: Optional[float]
    horizon_minutes: int
    confidence: str
    reason: str
    assumptions: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def recommend_safe_discharge_current(
    current_temp_c: Optional[float],
    latest_current_a: Optional[float],
    ambient_temp_c: Optional[float],
    latest_voltage_v: Optional[float],
    electrical_limits: Optional[Dict[str, Any]],
    thermal_limits: Optional[Dict[str, Any]],
    thermal_model_params: Optional[Dict[str, Any]],
    horizon_minutes: int = 10,
    uncertainty_margin_c: float = 1.5,
) -> SafeCurrentRecommendation:
    """
    Simulate candidate discharge currents I in [0, max_continuous_discharge_a] and
    find the highest current keeping predicted temperature + uncertainty below safety target.
    """
    if current_temp_c is None or latest_current_a is None:
        return SafeCurrentRecommendation(
            available=False,
            current_battery_current_a=latest_current_a,
            recommended_max_current_a=None,
            required_reduction_a=None,
            predicted_temp_at_current_a=None,
            predicted_temp_at_recommended_c=None,
            safety_target_temp_c=None,
            horizon_minutes=horizon_minutes,
            confidence="unavailable",
            reason="Recommendation unavailable: live battery temperature or current reading is missing.",
            assumptions={},
        )

    elec = electrical_limits or {}
    therm = thermal_limits or {}

    max_cont_a = float(elec.get("max_continuous_discharge_a") or 100.0)
    max_power_kw = float(elec.get("max_discharge_power_kw") or 50.0)
    voltage_v = float(latest_voltage_v) if latest_voltage_v and latest_voltage_v > 0 else 48.0
    power_cap_a = (max_power_kw * 1000.0) / voltage_v
    electrical_ceiling_a = round(min(max_cont_a, power_cap_a), 2)

    warning_c = float(therm.get("warning_temp_c") or 45.0)
    critical_c = float(therm.get("critical_temp_c") or 55.0)
    safety_target = warning_c

    amb_c = float(ambient_temp_c) if ambient_temp_c is not None else 25.0
    r_int, c_th, h_cool, is_calibrated = resolve_thermal_params(thermal_model_params)

    pred_at_current = simulate_physics_temperature(
        current_temp_c=current_temp_c,
        current_a=abs(latest_current_a),
        ambient_temp_c=amb_c,
        horizon_minutes=horizon_minutes,
        internal_resistance_ohm=r_int,
        thermal_mass_j_per_k=c_th,
        cooling_coeff_w_per_k=h_cool,
    )

    if current_temp_c >= critical_c:
        return SafeCurrentRecommendation(
            available=True,
            current_battery_current_a=round(latest_current_a, 2),
            recommended_max_current_a=0.0,
            required_reduction_a=round(max(0.0, latest_current_a), 2),
            predicted_temp_at_current_a=pred_at_current,
            predicted_temp_at_recommended_c=current_temp_c,
            safety_target_temp_c=safety_target,
            horizon_minutes=horizon_minutes,
            confidence="moderate" if is_calibrated else "provisional",
            reason=f"Critical temperature reached ({current_temp_c:.1f}°C >= {critical_c:.1f}°C). Stop discharge immediately (0 A).",
            assumptions={
                "internal_resistance_ohm": r_int,
                "thermal_mass_j_per_k": c_th,
                "cooling_coeff_w_per_k": h_cool,
                "calibrated": is_calibrated,
                "uncertainty_margin_c": uncertainty_margin_c,
                "electrical_ceiling_a": electrical_ceiling_a,
            },
        )

    effective_target = safety_target - uncertainty_margin_c
    candidates = np.linspace(0.0, electrical_ceiling_a, 41)
    best_a = 0.0
    pred_at_best = simulate_physics_temperature(
        current_temp_c=current_temp_c,
        current_a=0.0,
        ambient_temp_c=amb_c,
        horizon_minutes=horizon_minutes,
        internal_resistance_ohm=r_int,
        thermal_mass_j_per_k=c_th,
        cooling_coeff_w_per_k=h_cool,
    )

    for cand_a in candidates:
        pred_t = simulate_physics_temperature(
            current_temp_c=current_temp_c,
            current_a=float(cand_a),
            ambient_temp_c=amb_c,
            horizon_minutes=horizon_minutes,
            internal_resistance_ohm=r_int,
            thermal_mass_j_per_k=c_th,
            cooling_coeff_w_per_k=h_cool,
        )
        if pred_t <= effective_target:
            best_a = float(cand_a)
            pred_at_best = pred_t
        else:
            break

    best_a = round(min(best_a, electrical_ceiling_a), 1)
    reduction_a = round(max(0.0, abs(latest_current_a) - best_a), 1)

    if reduction_a > 0.5:
        reason = (
            f"At {abs(latest_current_a):.1f} A, temperature is projected to reach {pred_at_current:.1f}°C "
            f"within {horizon_minutes} min (target < {safety_target:.1f}°C). Limit discharge to {best_a:.1f} A."
        )
    else:
        reason = (
            f"Current draw ({abs(latest_current_a):.1f} A) stays below {safety_target:.1f}°C thermal limit "
            f"with {uncertainty_margin_c:.1f}°C safety margin. Safe ceiling: {best_a:.1f} A."
        )

    return SafeCurrentRecommendation(
        available=True,
        current_battery_current_a=round(latest_current_a, 2),
        recommended_max_current_a=best_a,
        required_reduction_a=reduction_a,
        predicted_temp_at_current_a=pred_at_current,
        predicted_temp_at_recommended_c=pred_at_best,
        safety_target_temp_c=safety_target,
        horizon_minutes=horizon_minutes,
        confidence="moderate" if is_calibrated else "provisional",
        reason=reason,
        assumptions={
            "internal_resistance_ohm": r_int,
            "thermal_mass_j_per_k": c_th,
            "cooling_coeff_w_per_k": h_cool,
            "calibrated": is_calibrated,
            "uncertainty_margin_c": uncertainty_margin_c,
            "electrical_ceiling_a": electrical_ceiling_a,
        },
    )
