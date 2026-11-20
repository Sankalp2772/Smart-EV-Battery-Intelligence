"""Automated tests for telemetry query and retrieval endpoints."""

from datetime import datetime, timezone, timedelta


def test_get_latest_telemetry(client, valid_telemetry_payload):
    """Retrieve the most recent record for a given vehicle."""
    base_time = datetime(2026, 10, 29, 10, 0, 0, tzinfo=timezone.utc)

    # Insert 3 records with increasing timestamps
    for i in range(3):
        rec = valid_telemetry_payload.copy()
        rec["timestamp"] = (base_time + timedelta(minutes=i)).isoformat()
        rec["voltage"] = 390.0 + i
        client.post("/api/v1/telemetry", json=rec)

    response = client.get("/api/v1/telemetry/latest?vehicle_id=TEST-EV-001")
    assert response.status_code == 200
    data = response.json()
    assert data["voltage"] == 392.0  # Latest timestamp record


def test_get_latest_telemetry_not_found(client):
    """Return HTTP 404 when querying latest telemetry for an unknown vehicle."""
    response = client.get("/api/v1/telemetry/latest?vehicle_id=NON-EXISTENT-VEHICLE")
    assert response.status_code == 404
    assert "No telemetry records found" in response.json()["detail"]


def test_get_historical_telemetry_pagination(client, valid_telemetry_payload):
    """Test historical telemetry pagination and page count calculation."""
    base_time = datetime(2026, 10, 29, 11, 0, 0, tzinfo=timezone.utc)

    # Insert 5 records
    for i in range(5):
        rec = valid_telemetry_payload.copy()
        rec["timestamp"] = (base_time + timedelta(seconds=i)).isoformat()
        client.post("/api/v1/telemetry", json=rec)

    # Query page 1 with page_size=2
    res_p1 = client.get("/api/v1/telemetry?vehicle_id=TEST-EV-001&page=1&page_size=2")
    assert res_p1.status_code == 200
    p1_data = res_p1.json()
    assert p1_data["total"] == 5
    assert len(p1_data["items"]) == 2
    assert p1_data["page"] == 1
    assert p1_data["page_size"] == 2
    assert p1_data["total_pages"] == 3

    # Query page 3 with page_size=2 (should contain 1 remaining item)
    res_p3 = client.get("/api/v1/telemetry?vehicle_id=TEST-EV-001&page=3&page_size=2")
    assert res_p3.status_code == 200
    p3_data = res_p3.json()
    assert len(p3_data["items"]) == 1


def test_get_historical_telemetry_time_filter(client, valid_telemetry_payload):
    """Test time bounding filters on historical telemetry queries."""
    t0 = datetime(2026, 10, 29, 12, 0, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 10, 29, 12, 5, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 10, 29, 12, 10, 0, tzinfo=timezone.utc)

    for t in [t0, t1, t2]:
        rec = valid_telemetry_payload.copy()
        rec["timestamp"] = t.isoformat()
        client.post("/api/v1/telemetry", json=rec)

    # Filter between t0 and t1 inclusive (should match 2 records: t0 and t1)
    url = f"/api/v1/telemetry?vehicle_id=TEST-EV-001&start_time={t0.isoformat()}&end_time={t1.isoformat()}"
    response = client.get(url)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2


def test_reject_invalid_time_range(client):
    """Return HTTP 400 when start_time > end_time."""
    start = datetime(2026, 10, 29, 15, 0, 0, tzinfo=timezone.utc).isoformat()
    end = datetime(2026, 10, 29, 14, 0, 0, tzinfo=timezone.utc).isoformat()

    url = f"/api/v1/telemetry?start_time={start}&end_time={end}"
    response = client.get(url)
    assert response.status_code == 400
    assert "must be earlier than or equal to" in response.json()["detail"]
