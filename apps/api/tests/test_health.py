"""Tests for FastAPI health check endpoints."""
from fastapi.testclient import TestClient
from src.main import app

client = TestClient(app)


def test_root_health():
    """Verify system health endpoint returns 200 OK and status ok."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "replypilot-api"


def test_api_v1_health():
    """Verify v1 health check endpoint."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["version"] == "0.1.0"
