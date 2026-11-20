"""Power and Energy Analysis using trapezoidal numerical integration.

Sign Convention (Project Standard):
------------------------------------
- Voltage: Terminal voltage in Volts (V), always > 0.
- Current: Amperes (A).
    * Current > 0 A: Discharging. Power delivered OUT of the battery to the vehicle motor.
      Instantaneous power is POSITIVE (> 0 kW).
    * Current < 0 A: Charging / Regenerative Braking. Power delivered INTO the battery.
      Instantaneous power is NEGATIVE (< 0 kW).
    * Current == 0 A: Rest / Idle (0 kW).
- Instantaneous Power: P = (V * I) / 1000.0 in kilowatts (kW).
- Energy: Numerical integration of power over time in kilowatt-hours (kWh).
  Distinct from instantaneous power.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Union
import pandas as pd
import numpy as np

from ml.validation import prepare_telemetry_dataframe, DataQualityReport


@dataclass
class EnergyAnalysisResult:
    """Summary metrics of integrated electrical energy."""

    discharge_kwh: float = 0.0
    charge_kwh: float = 0.0
    net_energy_kwh: float = 0.0
    duration_seconds: float = 0.0
    active_driving_seconds: float = 0.0
    active_charging_seconds: float = 0.0
    idle_seconds: float = 0.0
    avg_discharge_power_kw: float = 0.0
    avg_charge_power_kw: float = 0.0
    peak_discharge_power_kw: float = 0.0
    peak_charge_power_kw: float = 0.0
    integrated_intervals: int = 0
    skipped_large_gaps: int = 0
    quality_report: Optional[DataQualityReport] = None


def calculate_energy_consumption(
    records: Union[List[Dict[str, Any]], pd.DataFrame],
    max_gap_seconds: float = 120.0,
) -> EnergyAnalysisResult:
    """
    Integrate timestamped instantaneous power into kilowatt-hours (kWh).

    Uses trapezoidal numerical integration with zero-crossing sub-interval resolution
    to accurately partition discharge energy from regenerative charging energy.

    Guarantees:
    - Gaps greater than `max_gap_seconds` (e.g., parking / vehicle key-off) are NOT
      interpolated across, preventing artificial phantom energy accumulation.
    - Zero-length intervals (duplicate timestamps) are skipped.
    """
    df, quality = prepare_telemetry_dataframe(records, min_records=2, max_gap_seconds=max_gap_seconds)
    result = EnergyAnalysisResult(quality_report=quality)

    if not quality.is_sufficient or len(df) < 2:
        return result

    timestamps = df["timestamp"].values
    voltages = df["voltage"].values
    currents = df["current"].values
    # Instantaneous power in kW: P = (V * I) / 1000
    powers = (voltages * currents) / 1000.0

    discharge_kwh = 0.0
    charge_kwh = 0.0
    integrated_intervals = 0
    skipped_gaps = 0

    discharge_powers = []
    charge_powers = []

    active_driving_s = 0.0
    active_charging_s = 0.0
    idle_s = 0.0

    for i in range(1, len(df)):
        t_prev = pd.Timestamp(timestamps[i - 1])
        t_curr = pd.Timestamp(timestamps[i])
        dt_seconds = (t_curr - t_prev).total_seconds()

        # Skip zero or negative time intervals (e.g., clock skew or exact duplicates)
        if dt_seconds <= 0.0:
            continue

        # Cap large gaps: do not integrate over vehicle-off intervals
        if dt_seconds > max_gap_seconds:
            skipped_gaps += 1
            continue

        p_prev = float(powers[i - 1])
        p_curr = float(powers[i])
        hours = dt_seconds / 3600.0

        integrated_intervals += 1

        # Track activity duration
        mid_power = 0.5 * (p_prev + p_curr)
        if mid_power > 0.05:
            active_driving_s += dt_seconds
            discharge_powers.append(mid_power)
        elif mid_power < -0.05:
            active_charging_s += dt_seconds
            charge_powers.append(abs(mid_power))
        else:
            idle_s += dt_seconds

        # Integrate with zero-crossing precision
        if (p_prev >= 0.0 and p_curr >= 0.0):
            # Pure discharge interval
            e_interval = 0.5 * (p_prev + p_curr) * hours
            discharge_kwh += e_interval
        elif (p_prev <= 0.0 and p_curr <= 0.0):
            # Pure charging / regen interval (stored as positive kWh magnitude)
            e_interval = 0.5 * (abs(p_prev) + abs(p_curr)) * hours
            charge_kwh += e_interval
        else:
            # Sign transition: calculate zero-crossing fraction
            total_span = abs(p_prev) + abs(p_curr)
            if total_span > 0:
                frac_prev = abs(p_prev) / total_span
                dt_prev_s = dt_seconds * frac_prev
                dt_curr_s = dt_seconds * (1.0 - frac_prev)

                e_prev = 0.5 * abs(p_prev) * (dt_prev_s / 3600.0)
                e_curr = 0.5 * abs(p_curr) * (dt_curr_s / 3600.0)

                if p_prev > 0.0:
                    discharge_kwh += e_prev
                    charge_kwh += e_curr
                else:
                    charge_kwh += e_prev
                    discharge_kwh += e_curr

    total_duration = float((df["timestamp"].iloc[-1] - df["timestamp"].iloc[0]).total_seconds())

    result.discharge_kwh = round(discharge_kwh, 4)
    result.charge_kwh = round(charge_kwh, 4)
    # Net energy = energy drawn from battery minus energy recovered into battery
    result.net_energy_kwh = round(discharge_kwh - charge_kwh, 4)
    result.duration_seconds = round(total_duration, 1)
    result.active_driving_seconds = round(active_driving_s, 1)
    result.active_charging_seconds = round(active_charging_s, 1)
    result.idle_seconds = round(idle_s, 1)
    result.integrated_intervals = integrated_intervals
    result.skipped_large_gaps = skipped_gaps

    if discharge_powers:
        result.avg_discharge_power_kw = round(float(np.mean(discharge_powers)), 3)
        result.peak_discharge_power_kw = round(float(np.max(powers[powers > 0])), 3) if (powers > 0).any() else 0.0

    if charge_powers:
        result.avg_charge_power_kw = round(float(np.mean(charge_powers)), 3)
        result.peak_charge_power_kw = round(float(np.max(np.abs(powers[powers < 0]))), 3) if (powers < 0).any() else 0.0

    return result
