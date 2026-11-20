"""Automated tests for analytics data validation and cleaning."""

from datetime import datetime, timezone, timedelta
import pandas as pd
import pytest

from ml.validation import prepare_telemetry_dataframe


def test_prepare_telemetry_clean(valid_telemetry_payload):
    """Test valid records pass preparation cleanly with no issues."""
    records = []
    base_time = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)
    for i in range(10):
        rec = valid_telemetry_payload.copy()
        rec["timestamp"] = (base_time + timedelta(seconds=i)).isoformat()
        records.append(rec)

    df, report = prepare_telemetry_dataframe(records)
    assert report.is_sufficient is True
    assert report.valid_records == 10
    assert report.dropped_duplicates == 0
    assert report.dropped_invalid_rows == 0
    assert "instantaneous_power_kw" in df.columns


def test_prepare_telemetry_drops_duplicates(valid_telemetry_payload):
    """Ensure duplicate timestamps are identified, dropped, and recorded in report."""
    base_time = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)
    rec1 = valid_telemetry_payload.copy()
    rec1["timestamp"] = base_time.isoformat()
    rec2 = valid_telemetry_payload.copy()
    rec2["timestamp"] = base_time.isoformat()  # Duplicate

    records = [rec1, rec2]
    df, report = prepare_telemetry_dataframe(records, min_records=1)
    assert len(df) == 1
    assert report.dropped_duplicates == 1


def test_prepare_telemetry_rejects_physical_bounds(valid_telemetry_payload):
    """Reject rows violating physical bounds without mutating valid rows."""
    base_time = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)

    rec_good = valid_telemetry_payload.copy()
    rec_good["timestamp"] = base_time.isoformat()

    rec_bad_voltage = valid_telemetry_payload.copy()
    rec_bad_voltage["timestamp"] = (base_time + timedelta(seconds=1)).isoformat()
    rec_bad_voltage["voltage"] = -10.0

    rec_bad_soc = valid_telemetry_payload.copy()
    rec_bad_soc["timestamp"] = (base_time + timedelta(seconds=2)).isoformat()
    rec_bad_soc["soc"] = 120.0

    records = [rec_good, rec_bad_voltage, rec_bad_soc]
    df, report = prepare_telemetry_dataframe(records, min_records=1)

    assert len(df) == 1
    assert report.dropped_invalid_rows == 2
    assert "Excluded 2 row(s) violating physical bounds." in report.issues


def test_prepare_telemetry_detects_large_gaps(valid_telemetry_payload):
    """Ensure gaps exceeding threshold are flagged in report."""
    base_time = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)

    rec1 = valid_telemetry_payload.copy()
    rec1["timestamp"] = base_time.isoformat()

    rec2 = valid_telemetry_payload.copy()
    # Gap of 300 seconds (> default 120s max gap)
    rec2["timestamp"] = (base_time + timedelta(seconds=300)).isoformat()

    df, report = prepare_telemetry_dataframe([rec1, rec2], min_records=2, max_gap_seconds=120.0)
    assert report.has_large_time_gaps is True
    assert report.max_interval_seconds == 300.0
