"""Tests for CSV telemetry ingestion pipeline and API endpoint."""

import io
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.models.telemetry import TelemetryRecord
from backend.app.models.vehicle_profile import VehicleProfile
from backend.app.services.csv_ingest_service import (
    CsvIngestService,
    build_column_mapping,
)


def test_build_column_mapping_aliases():
    """Verify alias mapping for diverse CSV header representations."""
    headers = [
        "Timestamp (UTC)",
        "Voltage (V)",
        "Current (A)",
        "Power (W)",
        "SOC (%)",
        "Temperature (C)",
        "Capacity (Ah)",
        "Speed (km/h)",
    ]
    mapping = build_column_mapping(headers)
    assert mapping["timestamp"] == "Timestamp (UTC)"
    assert mapping["voltage"] == "Voltage (V)"
    assert mapping["current"] == "Current (A)"
    assert mapping["soc"] == "SOC (%))" or mapping["soc"] == "SOC (%)"
    assert mapping["battery_temperature"] == "Temperature (C)"
    assert mapping["speed"] == "Speed (km/h)"


def test_upload_csv_endpoint_success(client: TestClient, db_session: Session):
    """Test standard CSV upload with valid data and auto-profile registration."""
    csv_data = (
        "Timestamp,Voltage,Current,Temperature,SOC,Speed\n"
        "2026-10-24T10:00:00Z,400.0,25.0,30.0,85.0,50.0\n"
        "2026-10-24T10:00:01Z,399.5,26.0,30.1,84.9,51.0\n"
        "2026-10-24T10:00:02Z,399.0,25.5,30.2,84.8,50.5\n"
    )

    response = client.post(
        "/api/v1/telemetry/upload-csv",
        files={"file": ("test_log.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        data={"vehicle_id": "TEST-CSV-001"},
    )

    assert response.status_code == 200
    res_json = response.json()
    assert res_json["filename"] == "test_log.csv"
    assert res_json["vehicle_id"] == "TEST-CSV-001"
    assert res_json["total_rows"] == 3
    assert res_json["inserted_count"] == 3
    assert res_json["duplicate_count"] == 0
    assert res_json["invalid_rows"] == 0

    # Verify database persistence & power calculation
    records = db_session.query(TelemetryRecord).filter(TelemetryRecord.vehicle_id == "TEST-CSV-001").all()
    assert len(records) == 3
    for r in records:
        assert r.data_source == "uploaded_file"
        # Instantaneous power must be computed by backend (P = V * I / 1000)
        expected_kw = round((r.voltage * r.current) / 1000.0, 4)
        assert abs(r.instantaneous_power_kw - expected_kw) < 0.001

    # Verify minimal vehicle profile was auto-registered
    profile = db_session.query(VehicleProfile).filter(VehicleProfile.vehicle_id == "TEST-CSV-001").first()
    assert profile is not None
    assert profile.data_source_type == "uploaded_file"
    # Ensure engineering parameters remain genuinely unconfigured
    assert profile.battery_capacity_kwh is None


def test_upload_csv_malformed_rows_isolation(client: TestClient):
    """Test that individual malformed or incomplete rows do not abort valid rows."""
    csv_data = (
        "Timestamp,Voltage,Current,Temperature,SOC,Speed\n"
        "2026-10-24T10:10:00Z,400.0,20.0,28.0,90.0,40.0\n"
        "2026-10-24T10:10:01Z,,,,,\n"  # Completely empty measurements
        "2026-10-24T10:10:02Z,invalid_voltage,20.0,28.0,90.0,40.0\n"  # Malformed float
        "2026-10-24T10:10:03Z,400.0,20.0,28.0,150.0,40.0\n"  # Impossible SOC > 100%
        "2026-10-24T10:10:04Z,399.8,21.0,28.2,89.9,42.0\n"  # Valid
    )

    response = client.post(
        "/api/v1/telemetry/upload-csv",
        files={"file": ("malformed_test.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        data={"vehicle_id": "TEST-ISOLATION-001"},
    )

    assert response.status_code == 200
    res_json = response.json()
    assert res_json["total_rows"] == 5
    assert res_json["inserted_count"] == 2  # 2 valid rows
    assert res_json["invalid_rows"] == 3  # 3 invalid rows
    assert len(res_json["errors"]) == 3


def test_upload_csv_duplicate_handling(client: TestClient):
    """Test duplicate rows within the same CSV and across sequential uploads."""
    csv_data = (
        "Timestamp,Voltage,Current,Temperature,SOC,Speed\n"
        "2026-10-24T11:00:00Z,395.0,15.0,25.0,80.0,30.0\n"
        "2026-10-24T11:00:00Z,395.0,15.0,25.0,80.0,30.0\n"  # Duplicate in same file
    )

    response = client.post(
        "/api/v1/telemetry/upload-csv",
        files={"file": ("dup_test.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        data={"vehicle_id": "TEST-DUP-001"},
    )

    assert response.status_code == 200
    res_json = response.json()
    assert res_json["total_rows"] == 2
    assert res_json["inserted_count"] == 1
    assert res_json["duplicate_count"] == 1

    # Second upload of the same file should skip all records as duplicates
    res2 = client.post(
        "/api/v1/telemetry/upload-csv",
        files={"file": ("dup_test.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        data={"vehicle_id": "TEST-DUP-001"},
    )
    assert res2.status_code == 200
    res2_json = res2.json()
    assert res2_json["inserted_count"] == 0
    # Both rows in dup_test.csv are already in DB, so both are duplicates
    assert res2_json["duplicate_count"] == 2


def test_upload_csv_reject_empty_or_unsupported_file(client: TestClient):
    """Verify clean 400 errors for non-csv, missing headers, or empty files."""
    # Unsupported extension
    res_ext = client.post(
        "/api/v1/telemetry/upload-csv",
        files={"file": ("binary_blob.bin", io.BytesIO(b"\x00\x01\x02"), "application/octet-stream")},
    )
    assert res_ext.status_code == 400
    assert "Unsupported file format" in res_ext.json()["detail"]

    # Completely empty file
    res_empty = client.post(
        "/api/v1/telemetry/upload-csv",
        files={"file": ("empty.csv", io.BytesIO(b""), "text/csv")},
    )
    assert res_empty.status_code == 400
    assert "empty" in res_empty.json()["detail"].lower()

    # Missing critical columns
    res_missing = client.post(
        "/api/v1/telemetry/upload-csv",
        files={"file": ("missing_cols.csv", io.BytesIO(b"random_col,another_col\n1,2"), "text/csv")},
    )
    assert res_missing.status_code == 400
    assert "missing required battery telemetry columns" in res_missing.json()["detail"].lower()


def test_upload_real_concept_battery_log(client: TestClient):
    """Test importing rows with headers matching the actual concept battery log."""
    # Mimics actual Concept Green HV Battery Log with 'Timestamp (UTC)', 'Voltage (V)', etc.
    concept_log = (
        "Timestamp (UTC),Voltage (V),Current (A),Power (W),SOC (%),Temperature (C),Capacity (Ah),Speed (km/h)\n"
        "2026-10-24T10:09:52.194Z,,,,,,,0\n"  # Empty measurement
        "2026-10-24T10:11:26.458Z,57.375,0,0,89,28.9,90.0,0\n"  # Valid 48V/60V pack log
        "2026-10-24T10:11:31.458Z,57.375,0,0,89,28.9,90.0,0\n"  # Valid
    )

    response = client.post(
        "/api/v1/telemetry/upload-csv",
        files={"file": ("concept-green-hv-battery-log.csv", io.BytesIO(concept_log.encode("utf-8")), "text/csv")},
        data={"vehicle_id": "CONCEPT-GREEN-01"},
    )

    assert response.status_code == 200
    res_json = response.json()
    assert res_json["vehicle_id"] == "CONCEPT-GREEN-01"
    assert res_json["total_rows"] == 3
    assert res_json["inserted_count"] == 2
    assert res_json["invalid_rows"] == 1
