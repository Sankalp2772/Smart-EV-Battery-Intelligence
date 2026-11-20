"""Remaining driving range estimation based on usable energy and energy consumption."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union
import pandas as pd
import numpy as np

from ml.validation import prepare_telemetry_dataframe
from ml.energy import calculate_energy_consumption


@dataclass
class RangeEstimationResult:
    """Estimated remaining driving range and associated diagnostic context."""

    is_available: bool = False
    estimated_range_km: Optional[float] = None
    min_range_km: Optional[float] = None
    max_range_km: Optional[float] = None
    usable_energy_kwh: Optional[float] = None
    consumption_kwh_per_km: Optional[float] = None
    consumption_source: str = "unavailable"  # "empirical_driving", "baseline_fallback", "unavailable"
    battery_soc_percent: Optional[float] = None
    pack_capacity_kwh: Optional[float] = None
    explanation: str = ""
    limitations: List[str] = field(default_factory=list)


def estimate_remaining_range(
    telemetry_history: Union[List[Dict[str, Any]], pd.DataFrame],
    battery_capacity_kwh: Optional[float] = 60.0,
    reserve_soc_percent: float = 5.0,
    min_empirical_distance_km: float = 1.0,
    fallback_consumption_kwh_per_km: float = 0.18,
    max_gap_seconds: float = 600.0,
) -> RangeEstimationResult:
    """
    Estimate remaining EV range based on usable battery energy and consumption history.

    Energy & Distance Calculation:
    -------------------------------
    1. Usable Energy:
       E_usable = Capacity_kWh * max(0.0, (Current_SoC - Reserve_SoC)) / 100.0
    2. Empirical Consumption Rate (kWh/km):
       Derived from recent driving telemetry over interval where vehicle moved.
       Rate = Net_Discharge_Energy_kWh / Distance_Traveled_km
    3. Range:
       Estimated_Range_km = E_usable / Rate_kWh_per_km

    Graceful Failure & Limitations:
    -------------------------------
    - If capacity is None, <= 0 or history is empty, returns is_available=False with clear explanation.
    - If odometer or distance delta is insufficient (< min_empirical_distance_km), uses
      a documented baseline consumption with explicit limitation warnings rather than inventing data.
    - Includes an uncertainty band (±15%) reflecting real-world variability (terrain, climate, HVAC).
    """
    result = RangeEstimationResult()

    if battery_capacity_kwh is None:
        result.is_available = False
        result.explanation = "Battery capacity is unconfigured for this vehicle. Range estimation is unavailable."
        result.limitations = ["Configure battery_capacity_kwh in the vehicle profile to enable range estimation."]
        return result

    if battery_capacity_kwh <= 0.0:
        result.is_available = False
        result.explanation = f"Invalid battery capacity: {battery_capacity_kwh} kWh. Must be strictly positive."
        return result

    df, quality = prepare_telemetry_dataframe(telemetry_history, min_records=1, max_gap_seconds=max_gap_seconds)
    if df.empty:
        result.is_available = False
        result.explanation = "No valid telemetry records provided for range estimation."
        return result

    latest_record = df.iloc[-1]
    current_soc = float(latest_record["soc"])
    result.battery_soc_percent = round(current_soc, 2)
    result.pack_capacity_kwh = float(battery_capacity_kwh)

    # 1. Calculate usable energy
    effective_soc = max(0.0, current_soc - reserve_soc_percent)
    usable_kwh = round(battery_capacity_kwh * (effective_soc / 100.0), 3)
    result.usable_energy_kwh = usable_kwh

    if effective_soc <= 0.0:
        result.is_available = True
        result.estimated_range_km = 0.0
        result.min_range_km = 0.0
        result.max_range_km = 0.0
        result.consumption_source = "depleted_reserve"
        result.explanation = f"Battery SOC ({current_soc:.1f}%) is at or below the safety reserve buffer ({reserve_soc_percent:.1f}%)."
        return result

    # 2. Determine empirical distance and energy consumption
    empirical_distance_km = 0.0
    has_odometer = "odometer" in df.columns and df["odometer"].notna().sum() >= 2

    if has_odometer:
        odo_series = df["odometer"].dropna()
        empirical_distance_km = float(odo_series.iloc[-1] - odo_series.iloc[0])
    elif "speed" in df.columns and len(df) >= 2:
        # Integrated speed: sum(speed_kmh * dt_hours)
        dt_hours = df["timestamp"].diff().dt.total_seconds().fillna(0.0) / 3600.0
        empirical_distance_km = float((df["speed"] * dt_hours).sum())

    energy_res = calculate_energy_consumption(df, max_gap_seconds=max_gap_seconds)
    empirical_rate = None

    if empirical_distance_km >= min_empirical_distance_km and energy_res.discharge_kwh > 0.001:
        calc_rate = energy_res.discharge_kwh / empirical_distance_km
        # Sanity check against physical EV bounds (e.g. 0.08 to 0.45 kWh/km)
        if 0.08 <= calc_rate <= 0.45:
            empirical_rate = calc_rate
            result.consumption_source = "empirical_driving"
            result.limitations.append(
                f"Rate derived from {empirical_distance_km:.2f} km of recent driving ({calc_rate:.3f} kWh/km)."
            )
        else:
            result.limitations.append(
                f"Empirical rate ({calc_rate:.3f} kWh/km) is outside typical EV boundaries [0.08, 0.45]. Reverting to baseline."
            )

    # 3. Select final rate
    if empirical_rate is not None:
        final_rate = empirical_rate
    else:
        final_rate = fallback_consumption_kwh_per_km
        result.consumption_source = "baseline_fallback"
        result.limitations.append(
            f"Insufficient driving history ({empirical_distance_km:.2f} km < {min_empirical_distance_km:.1f} km). "
            f"Using standard baseline consumption rate of {fallback_consumption_kwh_per_km:.3f} kWh/km."
        )

    result.consumption_kwh_per_km = round(final_rate, 4)

    # 4. Compute range and uncertainty bounds
    estimated_km = usable_kwh / final_rate
    result.estimated_range_km = round(estimated_km, 1)
    result.min_range_km = round(estimated_km * 0.85, 1)  # -15% buffer for adverse climate/terrain
    result.max_range_km = round(estimated_km * 1.15, 1)  # +15% buffer for eco-driving
    result.is_available = True
    result.explanation = (
        f"Estimated range of {result.estimated_range_km} km computed from {usable_kwh:.1f} kWh usable energy "
        f"at {final_rate:.3f} kWh/km consumption."
    )
    result.limitations.append(
        "Estimated range assumes steady driving; auxiliary HVAC loads, ambient cold, and steep gradients reduce range."
    )

    return result
