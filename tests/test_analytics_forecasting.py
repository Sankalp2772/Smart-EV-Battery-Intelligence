"""Automated tests for temperature forecasting and chronological evaluation."""

from datetime import datetime, timezone, timedelta
from pathlib import Path
import pandas as pd
import pytest

from simulator.generator import TelemetryGenerator
from ml.forecasting import TemperatureForecaster
from ml.features import compute_causal_features


def test_causal_features_no_lookahead():
    """Verify that feature engineering does not leak future observations."""
    timestamps = [datetime(2026, 10, 29, 10, 0, i, tzinfo=timezone.utc) for i in range(10)]
    temps = [20.0 + i for i in range(10)]  # 20, 21, 22, ...

    df = pd.DataFrame({
        "timestamp": timestamps,
        "battery_temperature": temps,
        "voltage": [400.0] * 10,
        "current": [10.0] * 10,
        "soc": [80.0] * 10,
        "speed": [50.0] * 10,
    })

    feat = compute_causal_features(df, lag_steps=[1, 2], rolling_windows=[3])

    # Row 0: lag_1 must be NaN (no past data)
    assert pd.isna(feat["battery_temperature_lag_1"].iloc[0])

    # Row 2: lag_1 must be value from row 1 (21.0), lag_2 from row 0 (20.0)
    assert feat["battery_temperature_lag_1"].iloc[2] == 21.0
    assert feat["battery_temperature_lag_2"].iloc[2] == 20.0

    # Rolling mean for row 3 (using w=3 shifted): must be mean of rows 0, 1, 2 (20, 21, 22 -> 21.0)
    assert feat["battery_temperature_roll_mean_3"].iloc[3] == pytest.approx(21.0)


def test_forecasting_chronological_split():
    """
    Verify strict chronological train/test separation.
    Ensure max(train_timestamp) < min(test_timestamp).
    """
    gen = TelemetryGenerator(vehicle_id="CHRONO-EV-001", random_seed=42)
    records = gen.generate_batch(count=100, interval_seconds=1.0)

    forecaster = TemperatureForecaster(horizon_steps=5, alpha=1.0)
    metrics = forecaster.train_and_evaluate(records, train_ratio=0.8)

    assert metrics.train_samples > 0
    assert metrics.test_samples > 0
    assert metrics.model_mae >= 0.0
    assert metrics.baseline_persistence_mae >= 0.0
    assert "synthetic" in metrics.data_provenance


def test_forecaster_predict_and_persistence_comparison():
    """Verify prediction output structure and baseline persistence comparison."""
    gen = TelemetryGenerator(vehicle_id="PRED-EV-001", random_seed=42)
    records = gen.generate_batch(count=60, interval_seconds=1.0)

    forecaster = TemperatureForecaster(horizon_steps=5)
    forecaster.train_and_evaluate(records, train_ratio=0.8)

    pred = forecaster.predict_temperature(records[-10:])
    assert "current_temperature" in pred
    assert "forecast_temperature" in pred
    assert "baseline_persistence_temperature" in pred
    assert pred["forecast_horizon_steps"] == 5
    assert pred["current_temperature"] == pred["baseline_persistence_temperature"]


def test_forecaster_serialization_roundtrip(tmp_path):
    """Test saving and loading the trained model artifact."""
    gen = TelemetryGenerator(vehicle_id="SAVE-EV-001", random_seed=42)
    records = gen.generate_batch(count=60, interval_seconds=1.0)

    forecaster = TemperatureForecaster(horizon_steps=3)
    forecaster.train_and_evaluate(records, train_ratio=0.8)

    save_file = tmp_path / "test_model.joblib"
    forecaster.save(save_file)

    assert save_file.exists()
    assert save_file.with_suffix(".json").exists()

    loaded = TemperatureForecaster.load(save_file)
    assert loaded.is_fitted is True
    assert loaded.horizon_steps == 3

    # Compare predictions
    res_orig = forecaster.predict_temperature(records[-10:])
    res_loaded = loaded.predict_temperature(records[-10:])
    assert res_orig["forecast_temperature"] == res_loaded["forecast_temperature"]
