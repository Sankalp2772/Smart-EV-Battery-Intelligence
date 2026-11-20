"""Battery anomaly detection combining engineering thresholds and Isolation Forest."""

from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Union
import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest

from ml.validation import prepare_telemetry_dataframe


@dataclass
class ThresholdConfig:
    """
    Configurable engineering safety and operational thresholds.
    Can be parameterized dynamically per vehicle profile or use conservative fallbacks.
    When a threshold is None, that specific rule check is skipped.
    """

    # Temperature bounds (°C)
    over_temp_critical: Optional[float] = 55.0     # Immediate thermal runaway risk / fault
    over_temp_warning: Optional[float] = 45.0      # High operating temperature
    under_temp_warning: Optional[float] = -20.0    # Extreme sub-zero cold

    # Voltage bounds (V)
    under_voltage_fault: Optional[float] = 280.0   # Deep discharge / cell damage
    over_voltage_fault: Optional[float] = 430.0    # Overcharge protection

    # Current bounds (A)
    max_discharge_current: Optional[float] = 300.0 # Excessive discharge load
    max_charge_current: Optional[float] = -120.0   # Excessive fast-charging current

    # Dynamic rates of change
    max_temp_rate_deg_per_s: Optional[float] = 0.5 # Rapid thermal spike (> 0.5°C/s)
    max_soc_rate_percent_per_s: Optional[float] = 1.0 # Impossible sudden SOC swing


@dataclass
class AnomalyRecord:
    """Structured report of an individual detected anomaly or fault."""

    timestamp: str
    signal: str
    observed_value: float
    threshold_or_expected: float
    detection_method: str  # "rule_threshold" or "isolation_forest"
    severity: str          # "low", "medium", "high", "critical"
    is_fault: bool         # True if safety/physical boundary trip; False if statistical anomaly
    reason: str


class BatteryAnomalyDetector:
    """
    Multivariate Statistical & Machine Learning Anomaly Detector.

    Applies Isolation Forest across electrical and thermal operating signals:
    [voltage, current, battery_temperature, instantaneous_power_kw].
    """

    def __init__(self, contamination: float = 0.05, random_state: int = 42):
        self.contamination = contamination
        self.random_state = random_state
        self.feature_cols = ["voltage", "current", "battery_temperature", "instantaneous_power_kw"]
        self.model = IsolationForest(
            contamination=contamination,
            random_state=random_state,
            n_estimators=100,
        )
        self.is_fitted = False

    def fit(self, df: pd.DataFrame) -> "BatteryAnomalyDetector":
        """Train Isolation Forest baseline on nominal operating telemetry."""
        data = df[self.feature_cols].dropna()
        if len(data) >= 20:
            self.model.fit(data)
            self.is_fitted = True
        return self

    def predict_anomalies(self, df: pd.DataFrame) -> List[AnomalyRecord]:
        """Detect statistical outliers using fitted Isolation Forest."""
        if not self.is_fitted or df.empty:
            return []

        data = df[self.feature_cols].copy()
        # Drop rows with NaNs in feature cols for model scoring
        valid_indices = data.dropna().index
        if len(valid_indices) == 0:
            return []

        features = data.loc[valid_indices]
        preds = self.model.predict(features)  # -1 for anomaly, 1 for inlier
        scores = self.model.decision_function(features)

        anomalies = []
        for idx, pred, score in zip(valid_indices, preds, scores):
            if pred == -1:
                row = df.loc[idx]
                anomalies.append(
                    AnomalyRecord(
                        timestamp=pd.Timestamp(row["timestamp"]).isoformat(),
                        signal="multivariate_telemetry",
                        observed_value=round(float(score), 4),
                        threshold_or_expected=0.0,
                        detection_method="isolation_forest",
                        severity="medium",
                        is_fault=False,
                        reason=(
                            f"Statistical outlier detected by Isolation Forest (score: {score:.3f} < 0.0). "
                            f"Combined telemetry state deviates from baseline normal distribution."
                        ),
                    )
                )
        return anomalies


def detect_threshold_anomalies(
    df: pd.DataFrame,
    config: Optional[ThresholdConfig] = None,
) -> List[AnomalyRecord]:
    """Scan telemetry records for hard engineering threshold breaches and physical faults."""
    cfg = config or ThresholdConfig()
    anomalies: List[AnomalyRecord] = []

    if df.empty:
        return anomalies

    # Ensure timestamp is datetime for rate computations
    ts_series = pd.to_datetime(df["timestamp"], utc=True, format="mixed")
    # Calculate time deltas and rates for temporal checks
    dt = ts_series.diff().dt.total_seconds().fillna(1.0).replace(0.0, 1.0)
    d_temp = df["battery_temperature"].diff().fillna(0.0) / dt
    d_soc = df["soc"].diff().abs().fillna(0.0) / dt

    for i in range(len(df)):
        row = df.iloc[i]
        ts_str = pd.Timestamp(row["timestamp"]).isoformat()
        temp = float(row["battery_temperature"])
        volt = float(row["voltage"])
        curr = float(row["current"])
        trate = float(d_temp.iloc[i])
        srate = float(d_soc.iloc[i])

        # 1. Critical Over-temperature & Warning
        if cfg.over_temp_critical is not None and temp >= cfg.over_temp_critical:
            anomalies.append(
                AnomalyRecord(
                    timestamp=ts_str,
                    signal="battery_temperature",
                    observed_value=round(temp, 2),
                    threshold_or_expected=cfg.over_temp_critical,
                    detection_method="rule_threshold",
                    severity="critical",
                    is_fault=True,
                    reason=f"Battery temperature ({temp:.1f}°C) reached critical threshold ({cfg.over_temp_critical}°C). Thermal risk.",
                )
            )
        elif cfg.over_temp_warning is not None and temp >= cfg.over_temp_warning:
            anomalies.append(
                AnomalyRecord(
                    timestamp=ts_str,
                    signal="battery_temperature",
                    observed_value=round(temp, 2),
                    threshold_or_expected=cfg.over_temp_warning,
                    detection_method="rule_threshold",
                    severity="high",
                    is_fault=False,
                    reason=f"Elevated battery temperature ({temp:.1f}°C) exceeded operational warning threshold ({cfg.over_temp_warning}°C).",
                )
            )
        elif cfg.under_temp_warning is not None and temp <= cfg.under_temp_warning:
            anomalies.append(
                AnomalyRecord(
                    timestamp=ts_str,
                    signal="battery_temperature",
                    observed_value=round(temp, 2),
                    threshold_or_expected=cfg.under_temp_warning,
                    detection_method="rule_threshold",
                    severity="medium",
                    is_fault=False,
                    reason=f"Sub-zero battery temperature ({temp:.1f}°C) below operating threshold ({cfg.under_temp_warning}°C). Low lithium reactivity.",
                )
            )

        # 2. Voltage Faults
        if cfg.under_voltage_fault is not None and volt <= cfg.under_voltage_fault:
            anomalies.append(
                AnomalyRecord(
                    timestamp=ts_str,
                    signal="voltage",
                    observed_value=round(volt, 2),
                    threshold_or_expected=cfg.under_voltage_fault,
                    detection_method="rule_threshold",
                    severity="critical",
                    is_fault=True,
                    reason=f"Pack voltage ({volt:.1f} V) dropped below minimum safe cutoff threshold ({cfg.under_voltage_fault} V). Deep discharge risk.",
                )
            )
        elif cfg.over_voltage_fault is not None and volt >= cfg.over_voltage_fault:
            anomalies.append(
                AnomalyRecord(
                    timestamp=ts_str,
                    signal="voltage",
                    observed_value=round(volt, 2),
                    threshold_or_expected=cfg.over_voltage_fault,
                    detection_method="rule_threshold",
                    severity="critical",
                    is_fault=True,
                    reason=f"Pack voltage ({volt:.1f} V) exceeded maximum charge safety threshold ({cfg.over_voltage_fault} V). Overcharge risk.",
                )
            )

        # 3. Current Excursions
        if cfg.max_discharge_current is not None and curr >= cfg.max_discharge_current:
            anomalies.append(
                AnomalyRecord(
                    timestamp=ts_str,
                    signal="current",
                    observed_value=round(curr, 2),
                    threshold_or_expected=cfg.max_discharge_current,
                    detection_method="rule_threshold",
                    severity="high",
                    is_fault=False,
                    reason=f"Discharge current ({curr:.1f} A) exceeded continuous design limit ({cfg.max_discharge_current} A).",
                )
            )
        elif cfg.max_charge_current is not None and curr <= cfg.max_charge_current:
            anomalies.append(
                AnomalyRecord(
                    timestamp=ts_str,
                    signal="current",
                    observed_value=round(curr, 2),
                    threshold_or_expected=cfg.max_charge_current,
                    detection_method="rule_threshold",
                    severity="high",
                    is_fault=False,
                    reason=f"Charging current ({curr:.1f} A) exceeded maximum regenerative/charging acceptance limit ({cfg.max_charge_current} A).",
                )
            )

        # 4. Temperature Spike Rate
        if cfg.max_temp_rate_deg_per_s is not None and trate >= cfg.max_temp_rate_deg_per_s:
            anomalies.append(
                AnomalyRecord(
                    timestamp=ts_str,
                    signal="temp_rate_deg_per_s",
                    observed_value=round(trate, 3),
                    threshold_or_expected=cfg.max_temp_rate_deg_per_s,
                    detection_method="rule_threshold",
                    severity="high",
                    is_fault=False,
                    reason=f"Rapid thermal surge ({trate:.2f} °C/s) exceeds threshold ({cfg.max_temp_rate_deg_per_s} °C/s). Inspect module cooling.",
                )
            )

        # 5. Impossible SOC Jump
        if cfg.max_soc_rate_percent_per_s is not None and srate >= cfg.max_soc_rate_percent_per_s:
            anomalies.append(
                AnomalyRecord(
                    timestamp=ts_str,
                    signal="soc_rate_percent_per_s",
                    observed_value=round(srate, 3),
                    threshold_or_expected=cfg.max_soc_rate_percent_per_s,
                    detection_method="rule_threshold",
                    severity="medium",
                    is_fault=False,
                    reason=f"Physically impossible SOC jump rate ({srate:.2f} %/s) detected. Possible BMS sensor glitch.",
                )
            )

    return anomalies


def scan_telemetry_for_anomalies(
    records: Union[List[Dict[str, Any]], pd.DataFrame],
    detector: Optional[BatteryAnomalyDetector] = None,
    config: Optional[ThresholdConfig] = None,
) -> Dict[str, Any]:
    """
    Comprehensive anomaly scan combining rules and machine learning.

    Distinguishes operational anomalies from safety faults.
    """
    df, quality = prepare_telemetry_dataframe(records, min_records=1)
    if df.empty:
        return {
            "total_records_scanned": 0,
            "anomaly_count": 0,
            "fault_count": 0,
            "anomalies": [],
            "quality_report": asdict(quality),
        }

    # Run threshold checks
    threshold_anomalies = detect_threshold_anomalies(df, config=config)

    # Run ML detector if available or fitted
    ml_anomalies = []
    if detector is not None and detector.is_fitted:
        ml_anomalies = detector.predict_anomalies(df)

    all_anomalies = threshold_anomalies + ml_anomalies
    fault_count = sum(1 for a in all_anomalies if a.is_fault)

    return {
        "total_records_scanned": len(df),
        "anomaly_count": len(all_anomalies),
        "fault_count": fault_count,
        "is_clean": (len(all_anomalies) == 0),
        "anomalies": [asdict(a) for a in all_anomalies],
        "quality_report": asdict(quality),
    }
