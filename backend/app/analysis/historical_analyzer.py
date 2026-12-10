"""Historical CSV & Excel (XLS/XLSX) Battery Log Analyzer (Section 6 & 12)."""

from __future__ import annotations

import io
import re
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd


COLUMN_ALIASES: Dict[str, List[str]] = {
    "timestamp": ["timestamp", "time", "datetime", "date", "created_at", "ts", "time_utc", "iso_timestamp"],
    "voltage": ["voltage", "pack_voltage", "battery_voltage", "batt_v", "v_pack", "volts", "v"],
    "current": ["current", "pack_current", "battery_current", "batt_i", "i_pack", "amps", "a"],
    "power": ["power", "power_kw", "instantaneous_power_kw", "pack_power", "kw"],
    "battery_temp": ["battery_temp", "battery_temperature", "temperature", "temp", "pack_temp", "pack_temperature", "cell_temp", "cell_temperature", "temp_batt", "batt_temp", "t_batt"],
    "battery_temp_1": ["battery_temp_1", "temp_1", "sensor_1", "t1"],
    "battery_temp_2": ["battery_temp_2", "temp_2", "sensor_2", "t2"],
    "battery_temp_3": ["battery_temp_3", "temp_3", "sensor_3", "t3"],
    "soc": ["soc", "state_of_charge", "soc_pct", "soc_percentage", "battery_soc"],
    "ambient_temperature": ["ambient_temperature", "ambient_temp", "t_amb", "ambient"],
    "motor_temperature": ["motor_temperature", "motor_temp", "t_motor"],
    "controller_temperature": ["controller_temperature", "ctrl_temp", "controller_temp", "t_ctrl"],
    "speed": ["speed", "vehicle_speed", "ground_speed", "speed_kmh", "speed_kph", "kmh", "kph", "velocity"],
    "rpm": ["rpm", "motor_rpm"],
}


def load_tabular_file(file_bytes: bytes, filename: str) -> pd.DataFrame:
    """Load CSV, XLS, or XLSX safely without executing macros or formulas."""
    lower = filename.lower()
    if lower.endswith(".csv") or lower.endswith(".txt"):
        for enc in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                text = file_bytes.decode(enc)
                return pd.read_csv(io.StringIO(text))
            except UnicodeDecodeError:
                continue
        return pd.read_csv(io.BytesIO(file_bytes), encoding="latin-1")
    buf = io.BytesIO(file_bytes)
    if lower.endswith(".xlsx"):
        return pd.read_excel(buf, engine="openpyxl")
    elif lower.endswith(".xls"):
        return pd.read_excel(buf, engine="xlrd")
    raise ValueError("Unsupported file format. Please upload .csv, .xls, or .xlsx.")


def preview_dataframe_rows(df: pd.DataFrame, limit: int = 5) -> List[Dict[str, Any]]:
    """Convert head rows into strictly JSON-compliant Python primitives (no NaN/Inf/numpy scalars)."""
    subset = df.head(limit)
    rows: List[Dict[str, Any]] = []
    for _, row in subset.iterrows():
        clean_row: Dict[str, Any] = {}
        for col in subset.columns:
            val = row[col]
            if pd.isna(val):
                clean_row[str(col)] = ""
            elif isinstance(val, (np.floating, float)):
                clean_row[str(col)] = float(val) if np.isfinite(val) else ""
            elif isinstance(val, (np.integer, int)):
                clean_row[str(col)] = int(val)
            else:
                clean_row[str(col)] = str(val)
        rows.append(clean_row)
    return rows


def _normalize_header_name(col: str) -> str:
    """Normalize headers like 'Voltage (V)', 'SOC (%)', 'Speed (km/h)' -> 'voltage', 'soc', 'speed'."""
    s = str(col).strip().lower()
    s = re.sub(r"\([^)]*\)", "", s)  # strip parenthetical units like (v), (c), (%), (km/h), (ah)
    s = s.strip().replace(" ", "_").replace("-", "_")
    s = re.sub(r"_+", "_", s).strip("_")
    return s


def detect_column_mapping(columns: List[str]) -> Tuple[Dict[str, str], List[str]]:
    """
    Match raw file columns to canonical telemetry fields.
    Returns (detected_mapping, unmapped_columns).
    """
    normalized_lookup: Dict[str, str] = {}
    for col in columns:
        norm_stripped = _normalize_header_name(col)
        norm_raw = str(col).strip().lower().replace(" ", "_").replace("-", "_")
        if norm_raw not in normalized_lookup:
            normalized_lookup[norm_raw] = str(col)
        if norm_stripped and norm_stripped not in normalized_lookup:
            normalized_lookup[norm_stripped] = str(col)

    detected: Dict[str, str] = {}
    used_raw: set[str] = set()

    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in normalized_lookup and normalized_lookup[alias] not in used_raw:
                raw_name = normalized_lookup[alias]
                detected[canonical] = raw_name
                used_raw.add(raw_name)
                break

    unmapped = [str(c) for c in columns if str(c) not in used_raw]
    return detected, unmapped


def analyze_historical_dataframe(
    df_raw: pd.DataFrame,
    column_mapping: Optional[Dict[str, str]] = None,
    warning_temp_c: float = 45.0,
    critical_temp_c: float = 55.0,
    nominal_capacity_ah: Optional[float] = None,
    max_continuous_a: Optional[float] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], float, Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    """
    Clean, validate, and compute electrical, thermal, aggressiveness, and performance metrics.
    Distinguishes measured vs calculated vs estimated fields.
    """
    if df_raw.empty:
        raise ValueError("Uploaded file contains no rows.")

    auto_map, unmapped = detect_column_mapping(list(df_raw.columns))
    mapping = {**auto_map, **(column_mapping or {})}

    if "timestamp" not in mapping or mapping["timestamp"] not in df_raw.columns:
        raise ValueError("Timestamp column not detected. Please map the timestamp column explicitly.")

    work = pd.DataFrame()
    work["timestamp"] = pd.to_datetime(df_raw[mapping["timestamp"]], format="mixed", utc=True, errors="coerce")

    missing_counts: Dict[str, int] = {}
    for canonical in [
        "voltage", "current", "power", "battery_temp", "battery_temp_1",
        "battery_temp_2", "battery_temp_3", "soc", "ambient_temperature",
        "motor_temperature", "controller_temperature", "speed", "rpm",
    ]:
        col_name = mapping.get(canonical)
        if col_name and col_name in df_raw.columns:
            series = pd.to_numeric(df_raw[col_name], errors="coerce")
            missing_counts[canonical] = int(series.isna().sum())
            work[canonical] = series

    invalid_timestamps = int(work["timestamp"].isna().sum())
    work = work.dropna(subset=["timestamp"])
    duplicate_timestamps = int(work["timestamp"].duplicated().sum())
    work = work.sort_values("timestamp").drop_duplicates(subset=["timestamp"]).reset_index(drop=True)

    if len(work) < 2:
        raise ValueError("File must contain at least 2 valid timestamped telemetry rows.")

    dt_series = work["timestamp"].diff().dt.total_seconds().fillna(0.0)
    valid_dt = dt_series[dt_series > 0]
    median_dt_s = float(valid_dt.median()) if not valid_dt.empty else 1.0
    duration_s = float((work["timestamp"].iloc[-1] - work["timestamp"].iloc[0]).total_seconds())

    # Derived power if voltage & current exist (explicitly marked calculated)
    power_is_calculated = False
    if "power" not in work.columns and "voltage" in work.columns and "current" in work.columns:
        work["power"] = (work["voltage"] * work["current"]) / 1000.0
        power_is_calculated = True

    # Collect per-row battery temp dictionary (strictly battery sensors only, never motor/ctrl)
    temp_cols = [c for c in ["battery_temp", "battery_temp_1", "battery_temp_2", "battery_temp_3"] if c in work.columns]
    if temp_cols:
        work["max_batt_temp"] = work[temp_cols].max(axis=1)
        work["min_batt_temp"] = work[temp_cols].min(axis=1)
        work["sensor_delta"] = (work["max_batt_temp"] - work["min_batt_temp"]).fillna(0.0) if len(temp_cols) > 1 else 0.0
    else:
        work["max_batt_temp"] = np.nan
        work["sensor_delta"] = np.nan

    # Electrical Metrics
    v_col = work["voltage"].dropna() if "voltage" in work.columns else pd.Series(dtype=float)
    i_col = work["current"].dropna() if "current" in work.columns else pd.Series(dtype=float)
    p_col = work["power"].dropna() if "power" in work.columns else pd.Series(dtype=float)

    discharge_i = i_col[i_col > 0]
    charge_i = i_col[i_col < 0]

    # Trapezoidal energy & Ah discharge
    energy_kwh = 0.0
    ah_discharged = 0.0
    if "power" in work.columns:
        p_vals = work["power"].fillna(0.0).to_numpy(dtype=float)
        dt_vals = dt_series.to_numpy(dtype=float)
        for idx in range(1, len(work)):
            if 0 < dt_vals[idx] <= 300.0:
                energy_kwh += ((p_vals[idx - 1] + p_vals[idx]) / 2.0) * (dt_vals[idx] / 3600.0)
    if "current" in work.columns:
        i_vals = work["current"].fillna(0.0).clip(lower=0.0).to_numpy(dtype=float)
        dt_vals = dt_series.to_numpy(dtype=float)
        for idx in range(1, len(work)):
            if 0 < dt_vals[idx] <= 300.0:
                ah_discharged += ((i_vals[idx - 1] + i_vals[idx]) / 2.0) * (dt_vals[idx] / 3600.0)

    # Energy per km only when speed + timestamps exist
    energy_per_km: Optional[float] = None
    distance_km = 0.0
    if "speed" in work.columns:
        spd_vals = work["speed"].fillna(0.0).clip(lower=0.0).to_numpy(dtype=float)
        dt_vals = dt_series.to_numpy(dtype=float)
        for idx in range(1, len(work)):
            if 0 < dt_vals[idx] <= 300.0:
                distance_km += ((spd_vals[idx - 1] + spd_vals[idx]) / 2.0) * (dt_vals[idx] / 3600.0)
        if distance_km >= 0.1 and energy_kwh > 0:
            energy_per_km = round(energy_kwh / distance_km, 4)

    electrical_metrics = {
        "measured_avg_voltage_v": round(float(v_col.mean()), 2) if not v_col.empty else None,
        "measured_min_voltage_v": round(float(v_col.min()), 2) if not v_col.empty else None,
        "measured_max_voltage_v": round(float(v_col.max()), 2) if not v_col.empty else None,
        "measured_avg_current_a": round(float(i_col.mean()), 2) if not i_col.empty else None,
        "measured_peak_discharge_current_a": round(float(discharge_i.max()), 2) if not discharge_i.empty else None,
        "measured_avg_charging_current_a": round(float(abs(charge_i.mean())), 2) if not charge_i.empty else None,
        "measured_peak_current_a": round(float(i_col.abs().max()), 2) if not i_col.empty else None,
        "avg_power_kw": round(float(p_col.mean()), 3) if not p_col.empty else None,
        "peak_power_kw": round(float(p_col.abs().max()), 3) if not p_col.empty else None,
        "power_source": "calculated_from_v_i" if power_is_calculated else "measured",
        "calculated_total_energy_kwh": round(energy_kwh, 4),
        "calculated_discharge_ah": round(ah_discharged, 3),
        "estimated_distance_km": round(distance_km, 3) if "speed" in work.columns else None,
        "calculated_energy_per_km_kwh": energy_per_km,
    }

    # Thermal Analysis (Measured vs Estimated distinction)
    t_col = work["max_batt_temp"].dropna()
    if not t_col.empty:
        t_min = round(float(t_col.min()), 2)
        t_max = round(float(t_col.max()), 2)
        t_avg = round(float(t_col.mean()), 2)
        t_rise = round(float(t_col.iloc[-1] - t_col.iloc[0]), 2)
        rise_per_min = round(t_rise / (duration_s / 60.0), 3) if duration_s > 0 else 0.0

        dt_pos = dt_series.replace(0, np.nan)
        gradients = (work["max_batt_temp"].diff() / (dt_pos / 60.0)).dropna()
        max_gradient = round(float(gradients.abs().max()), 3) if not gradients.empty else 0.0
        heating_s = float(dt_series[(work["max_batt_temp"].diff().fillna(0) > 0.02)].sum())
        cooling_s = float(dt_series[(work["max_batt_temp"].diff().fillna(0) < -0.02)].sum())
        above_warn_s = float(dt_series[work["max_batt_temp"] >= warning_temp_c].sum())
        above_crit_s = float(dt_series[work["max_batt_temp"] >= critical_temp_c].sum())
        max_sensor_delta = round(float(work["sensor_delta"].max()), 2) if len(temp_cols) > 1 else None
        temp_data_status = "measured"
        estimated_max_temp = None
    else:
        t_min = t_max = t_avg = t_rise = rise_per_min = max_gradient = max_sensor_delta = None
        heating_s = cooling_s = above_warn_s = above_crit_s = 0.0
        temp_data_status = "missing_battery_temp_sensors"
        estimated_max_temp = None

    thermal_analysis = {
        "temperature_data_status": temp_data_status,
        "measured_sensors_present": temp_cols,
        "measured_avg_temp_c": t_avg,
        "measured_max_temp_c": t_max,
        "estimated_max_temp_c": estimated_max_temp,
        "measured_min_temp_c": t_min,
        "calculated_temp_rise_c": t_rise,
        "calculated_rise_rate_c_per_min": rise_per_min,
        "calculated_max_gradient_c_per_min": max_gradient,
        "measured_max_sensor_delta_c": max_sensor_delta,
        "heating_duration_seconds": round(heating_s, 1),
        "cooling_duration_seconds": round(cooling_s, 1),
        "duration_above_warning_seconds": round(above_warn_s, 1),
        "duration_above_critical_seconds": round(above_crit_s, 1),
        "thermal_stress_index": round(min(100.0, ((t_max or 25.0) / critical_temp_c) * 70.0 + (above_warn_s / max(duration_s, 1.0)) * 30.0), 1)
        if t_max is not None else None,
    }

    # Driving Aggressiveness Score (0–100) — Section 12
    ref_peak_a = float(max_continuous_a or (i_col.abs().max() if not i_col.empty else 100.0) or 100.0)
    peak_ratio = min(1.0, float(i_col.abs().max() / ref_peak_a)) if not i_col.empty else 0.0
    avg_ratio = min(1.0, float(i_col.abs().mean() / ref_peak_a)) if not i_col.empty else 0.0
    cv_i = min(1.0, float(i_col.std() / max(i_col.abs().mean(), 1.0))) if len(i_col) > 1 else 0.0
    high_curr_freq = float((i_col.abs() >= 0.75 * ref_peak_a).mean()) if not i_col.empty else 0.0

    # Acceleration intensity only when speed & timestamps are valid
    accel_factor = 0.0
    if "speed" in work.columns and len(valid_dt) > 0:
        dv_dt = (work["speed"].diff().abs() / dt_series.replace(0, np.nan)).dropna()
        if not dv_dt.empty:
            accel_factor = min(1.0, float(dv_dt.quantile(0.95) / 10.0))

    agg_score = round(
        100.0 * (0.30 * peak_ratio + 0.20 * avg_ratio + 0.20 * cv_i + 0.20 * high_curr_freq + 0.10 * accel_factor),
        1,
    )
    if agg_score < 25:
        agg_band = "Calm driving"
    elif agg_score < 50:
        agg_band = "Moderate driving"
    elif agg_score < 75:
        agg_band = "Aggressive driving"
    else:
        agg_band = "Extremely aggressive driving"

    aggressiveness_details = {
        "score": agg_score,
        "classification": agg_band,
        "factors": {
            "peak_current_ratio": round(peak_ratio * 100, 1),
            "avg_current_ratio": round(avg_ratio * 100, 1),
            "current_variation_pct": round(cv_i * 100, 1),
            "high_current_event_pct": round(high_curr_freq * 100, 1),
            "acceleration_intensity_pct": round(accel_factor * 100, 1),
        },
        "method": "weighted_current_power_and_timestamped_accel_v1",
    }

    # Battery Performance & Data Quality
    avg_c_rate = round(float(i_col.abs().mean() / nominal_capacity_ah), 2) if (not i_col.empty and nominal_capacity_ah) else None
    peak_c_rate = round(float(i_col.abs().max() / nominal_capacity_ah), 2) if (not i_col.empty and nominal_capacity_ah) else None

    data_quality = {
        "total_input_rows": int(len(df_raw)),
        "valid_cleaned_rows": int(len(work)),
        "invalid_timestamps_dropped": invalid_timestamps,
        "duplicate_timestamps_dropped": duplicate_timestamps,
        "median_sampling_interval_s": round(median_dt_s, 2),
        "missing_values_by_column": missing_counts,
        "unmapped_columns": unmapped,
        "applied_mapping": mapping,
    }

    metrics = {
        "session_duration_seconds": round(duration_s, 1),
        "electrical": electrical_metrics,
        "performance": {
            "avg_c_rate": avg_c_rate,
            "peak_c_rate": peak_c_rate,
            "power_utilization_pct": round(avg_ratio * 100, 1),
        },
        "data_quality": data_quality,
    }

    recommendations = {
        "thermal_risk": "HIGH" if (t_max is not None and t_max >= warning_temp_c) else "LOW",
        "notes": [
            f"Driving profile classified as {agg_band} ({agg_score}/100).",
            "Battery temperature sensors verified from actual telemetry." if temp_cols else "No battery temperature sensors found in file; thermal predictions skipped.",
        ],
    }

    # Normalize rows for DB storage
    normalized_rows: List[Dict[str, Any]] = []
    for idx, row in work.iterrows():
        b_temps = {c: float(row[c]) for c in temp_cols if pd.notna(row[c])}
        normalized_rows.append(
            {
                "timestamp": row["timestamp"].to_pydatetime(),
                "voltage": float(row["voltage"]) if "voltage" in work.columns and pd.notna(row["voltage"]) else None,
                "current": float(row["current"]) if "current" in work.columns and pd.notna(row["current"]) else None,
                "power": float(row["power"]) if "power" in work.columns and pd.notna(row["power"]) else None,
                "soc": float(row["soc"]) if "soc" in work.columns and pd.notna(row["soc"]) else None,
                "battery_temperatures": b_temps,
                "ambient_temperature": float(row["ambient_temperature"]) if "ambient_temperature" in work.columns and pd.notna(row["ambient_temperature"]) else None,
                "motor_temperature": float(row["motor_temperature"]) if "motor_temperature" in work.columns and pd.notna(row["motor_temperature"]) else None,
                "controller_temperature": float(row["controller_temperature"]) if "controller_temperature" in work.columns and pd.notna(row["controller_temperature"]) else None,
                "speed": float(row["speed"]) if "speed" in work.columns and pd.notna(row["speed"]) else None,
                "rpm": float(row["rpm"]) if "rpm" in work.columns and pd.notna(row["rpm"]) else None,
                "source": "upload",
            }
        )

    return normalized_rows, metrics, agg_score, aggressiveness_details, thermal_analysis, recommendations
