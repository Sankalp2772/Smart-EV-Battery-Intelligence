"""Data preparation, quality checks, and telemetry validation for analytics."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union
import pandas as pd
import numpy as np


@dataclass
class DataQualityReport:
    """Diagnostic breakdown of input telemetry data quality."""

    total_records: int = 0
    valid_records: int = 0
    dropped_duplicates: int = 0
    dropped_invalid_rows: int = 0
    time_span_seconds: float = 0.0
    median_interval_seconds: float = 0.0
    max_interval_seconds: float = 0.0
    has_large_time_gaps: bool = False
    is_sufficient: bool = False
    issues: List[str] = field(default_factory=list)


def prepare_telemetry_dataframe(
    records: Union[List[Dict[str, Any]], pd.DataFrame],
    min_records: int = 5,
    max_gap_seconds: float = 120.0,
) -> Tuple[pd.DataFrame, DataQualityReport]:
    """
    Validate, sanitize, sort, and profile incoming telemetry records.

    Rules & Handling:
    -----------------
    1. Timestamps: Parsed into UTC timezone-aware datetimes.
    2. Chronological Ordering: Telemetry is strictly sorted by timestamp ascending.
    3. Duplicate Handling: Duplicate timestamps for the same vehicle are removed,
       keeping the first recorded observation, and recorded in the diagnostic report.
    4. Physical Boundaries: Rows violating physical constraints are rejected
       (voltage <= 0, SoC outside [0, 100], speed < 0, out-of-bounds temperature).
       Invalid values are never invented or silently imputed.
    5. Temporal Continuity: Checks interval spacing and flags gaps exceeding `max_gap_seconds`.
    """
    report = DataQualityReport()

    if isinstance(records, pd.DataFrame):
        df = records.copy()
    elif isinstance(records, list):
        if not records:
            report.issues.append("Input telemetry list is empty.")
            return pd.DataFrame(), report
        df = pd.DataFrame(records)
    else:
        report.issues.append(f"Unsupported records type: {type(records)}")
        return pd.DataFrame(), report

    report.total_records = len(df)
    if df.empty:
        report.issues.append("Dataset is empty.")
        return df, report

    required_cols = ["timestamp", "voltage", "current", "battery_temperature", "soc", "speed"]
    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        report.issues.append(f"Missing required telemetry columns: {missing_cols}")
        return pd.DataFrame(), report

    # 1. Parse timestamps to UTC (supporting mixed ISO8601 precision)
    try:
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, format="mixed")
    except Exception as exc:
        report.issues.append(f"Failed to parse timestamps to UTC: {exc}")
        return pd.DataFrame(), report


    # 2. Drop rows with null timestamps
    df = df.dropna(subset=["timestamp"])

    # 3. Sort chronologically
    df = df.sort_values(by="timestamp").reset_index(drop=True)

    # 4. Handle duplicates
    dedup_cols = ["timestamp"]
    if "vehicle_id" in df.columns:
        dedup_cols = ["vehicle_id", "timestamp"]

    orig_len = len(df)
    df = df.drop_duplicates(subset=dedup_cols, keep="first").reset_index(drop=True)
    report.dropped_duplicates = orig_len - len(df)

    # 5. Validate numeric physical bounds
    valid_mask = (
        (df["voltage"] > 0.0)
        & (df["voltage"] <= 1200.0)
        & (df["soc"] >= 0.0)
        & (df["soc"] <= 100.0)
        & (df["speed"] >= 0.0)
        & (df["speed"] <= 400.0)
        & (df["battery_temperature"] >= -50.0)
        & (df["battery_temperature"] <= 120.0)
        & (df["current"] >= -1000.0)
        & (df["current"] <= 1000.0)
    )

    invalid_count = int((~valid_mask).sum())
    report.dropped_invalid_rows = invalid_count
    if invalid_count > 0:
        report.issues.append(f"Excluded {invalid_count} row(s) violating physical bounds.")
        df = df[valid_mask].reset_index(drop=True)

    report.valid_records = len(df)

    # 6. Profile time intervals
    if len(df) >= 2:
        deltas = df["timestamp"].diff().dt.total_seconds().iloc[1:]
        report.time_span_seconds = float((df["timestamp"].iloc[-1] - df["timestamp"].iloc[0]).total_seconds())
        report.median_interval_seconds = float(deltas.median())
        report.max_interval_seconds = float(deltas.max())
        if report.max_interval_seconds > max_gap_seconds:
            report.has_large_time_gaps = True
            report.issues.append(
                f"Maximum interval gap ({report.max_interval_seconds:.1f}s) exceeds threshold ({max_gap_seconds:.1f}s)."
            )

    # 7. Ensure instantaneous power exists
    if "instantaneous_power_kw" not in df.columns:
        df["instantaneous_power_kw"] = (df["voltage"] * df["current"]) / 1000.0

    # 8. Check sufficiency
    if report.valid_records >= min_records:
        report.is_sufficient = True
    else:
        report.issues.append(
            f"Valid record count ({report.valid_records}) is less than required minimum ({min_records})."
        )

    return df, report
