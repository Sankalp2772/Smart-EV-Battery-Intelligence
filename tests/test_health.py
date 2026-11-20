"""Automated tests for health check endpoints."""

from unittest.mock import MagicMock
from backend.app.services.health_service import check_health


def test_root_health_endpoint(client):
    """Test top-level /health endpoint returns healthy status when database is connected."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "Smart EV Battery Intelligence API"
    assert data["database"]["status"] == "connected"
    assert "timestamp" in data


def test_api_v1_health_endpoint(client):
    """Test /api/v1/health endpoint parity."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"]["status"] == "connected"


def test_root_metadata_endpoint(client):
    """Test root / metadata endpoint returns application links."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["docs_url"] == "/docs"
    assert data["health_url"] == "/health"
    assert data["api_v1_prefix"] == "/api/v1"


def test_health_check_database_disconnected():
    """Verify health check reports 'degraded' when database ping fails."""
    mock_db = MagicMock()
    mock_db.execute.side_effect = Exception("Connection refused by database host")
    mock_db.bind.dialect.name = "postgresql"

    result = check_health(mock_db)
    assert result.status == "degraded"
    assert result.database.status == "disconnected"
    assert "Connection refused" in result.database.details
