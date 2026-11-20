"""Causal feature engineering for time-series battery telemetry.

Ensures no lookahead / future-data leakage by strictly using past observations.
"""

from typing import List, Tuple
import pandas as pd
import numpy as np


def compute_causal_features(
    df: pd.DataFrame,
    lag_steps: List[int] = [1, 2, 3],
    rolling_windows: List[int] = [5, 10],
) -> pd.DataFrame:
    """
    Extract causal lag and rolling features from telemetry.

    Guarantees:
    - No future data leakage: rolling windows are computed using `closed='left'`
      or shifted by 1 so current target time is never included in rolling statistics.
    - Lag features strictly index preceding timestamps.
    """
    feat_df = df.copy()

    # Base electrical & operational columns
    if "instantaneous_power_kw" not in feat_df.columns:
        feat_df["instantaneous_power_kw"] = (feat_df["voltage"] * feat_df["current"]) / 1000.0

    # Ensure dt (seconds) between observations
    dt = feat_df["timestamp"].diff().dt.total_seconds().fillna(1.0)
    # Avoid division by zero
    dt = dt.replace(0.0, 1.0)
    feat_df["dt_seconds"] = dt

    # Temperature rate of change (°C / s) - strictly backward looking
    temp_diff = feat_df["battery_temperature"].diff().fillna(0.0)
    feat_df["temp_rate_deg_per_s"] = temp_diff / dt

    # Causal lag features
    lagged_signals = ["battery_temperature", "current", "voltage", "instantaneous_power_kw", "soc"]
    for sig in lagged_signals:
        if sig in feat_df.columns:
            for lag in lag_steps:
                feat_df[f"{sig}_lag_{lag}"] = feat_df[sig].shift(lag)

    # Causal rolling features (shift by 1 so current sample is excluded)
    rolling_signals = ["battery_temperature", "current", "instantaneous_power_kw"]
    for sig in rolling_signals:
        if sig in feat_df.columns:
            for w in rolling_windows:
                feat_df[f"{sig}_roll_mean_{w}"] = feat_df[sig].shift(1).rolling(window=w, min_periods=1).mean()
                feat_df[f"{sig}_roll_std_{w}"] = feat_df[sig].shift(1).rolling(window=w, min_periods=1).std().fillna(0.0)

    # Ambient temp difference if ambient temperature is present
    if "ambient_temperature" in feat_df.columns and feat_df["ambient_temperature"].notna().any():
        feat_df["temp_diff_ambient"] = feat_df["battery_temperature"] - feat_df["ambient_temperature"].fillna(25.0)

    return feat_df
