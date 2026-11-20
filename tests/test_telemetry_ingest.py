"""Automated tests for telemetry ingestion endpoints."""

from datetime import datetime, timezone, timedelta


def test_ingest_single_telemetry_success(client, valid_telemetry_payload):
    """Test successful ingestion of a single valid telemetry record."""
    response = client.post("/api/v1/telemetry", json=valid_telemetry_payload)
    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert data["vehicle_id"] == valid_telemetry_payload["vehicle_id"]
    # Power = (395.2 * 42.5) / 1000 = 16.796 kW
    expected_power = round((395.2 * 42.5) / 1000.0, 4)
    assert data["instantaneous_power_kw"] == expected_power
    assert "created_at" in data


def test_ingest_duplicate_telemetry_conflict(client, valid_telemetry_payload):
    """Reject duplicate telemetry for the same vehicle and timestamp with HTTP 409."""
    # First ingestion succeeds
    res1 = client.post("/api/v1/telemetry", json=valid_telemetry_payload)
    assert res1.status_code == 201

    # Second ingestion with identical vehicle_id and timestamp returns 409 Conflict
    res2 = client.post("/api/v1/telemetry", json=valid_telemetry_payload)
    assert res2.status_code == 409
    assert "already exists" in res2.json()["detail"]


def test_ingest_telemetry_validation_error(client, valid_telemetry_payload):
    """Reject invalid telemetry with HTTP 422 Unprocessable Entity."""
    invalid_payload = valid_telemetry_payload.copy()
    invalid_payload["soc"] = 125.0  # Impossible SOC

    response = client.post("/api/v1/telemetry", json=invalid_payload)
    assert response.status_code == 422
    assert "soc" in str(response.json())


def test_ingest_batch_telemetry_success(client, valid_telemetry_payload):
    """Test successful ingestion of a batch of telemetry records."""
    base_time = datetime(2026, 10, 29, 13, 0, 0, tzinfo=timezone.utc)
    records = []
    for i in range(5):
        record = valid_telemetry_payload.copy()
        record["timestamp"] = (base_time + timedelta(seconds=i)).isoformat()
        records.append(record)

    response = client.post("/api/v1/telemetry/batch", json={"records": records})
    assert response.status_code == 201
    data = response.json()
    assert data["total_received"] == 5
    assert data["inserted_count"] == 5
    assert data["failed_count"] == 0
    assert len(data["errors"]) == 0


def test_ingest_batch_telemetry_with_duplicates(client, valid_telemetry_payload):
    """Batch ingestion isolates duplicates and reports them in errors without crashing."""
    t0 = datetime(2026, 10, 29, 14, 0, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 10, 29, 14, 0, 1, tzinfo=timezone.utc)

    # Pre-insert record at t0
    rec0 = valid_telemetry_payload.copy()
    rec0["timestamp"] = t0.isoformat()
    client.post("/api/v1/telemetry", json=rec0)

    # Now attempt batch with rec0 (duplicate) and rec1 (new)
    rec1 = valid_telemetry_payload.copy()
    rec1["timestamp"] = t1.isoformat()

    batch_payload = {"records": [rec0, rec1]}
    response = client.post("/api/v1/telemetry/batch", json=batch_payload)
    assert response.status_code == 201
    data = response.json()
    assert data["total_received"] == 2
    assert data["inserted_count"] == 1
    assert data["failed_count"] == 1
    assert len(data["errors"]) == 1
    assert data["errors"][0]["index"] == 0


def test_ingest_batch_empty_records_rejected(client):
    """Reject empty batch submission."""
    response = client.post("/api/v1/telemetry/batch", json={"records": []})
    assert response.status_code == 422
