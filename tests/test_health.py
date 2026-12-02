from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_home_page():
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Return Shield API is online" in response.text
    assert 'href="/docs"' in response.text


def test_root_health():
    """Verify that GET /health matches exact Phase 1 specification."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data == {
        "status": "ok",
        "service": "Return Shield API",
    }


def test_v1_health():
    """Verify that GET /api/v1/health responds with operational metadata."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "Return Shield API"
    assert data["version"] == "v1"


def test_readiness_reports_required_dependencies():
    response = client.get("/ready")
    data = response.json()

    assert response.status_code == 200
    assert data["status"] == "ready"
    assert data["checks"] == {
        "database": "available",
        "fraud_model": "available",
        "evidence_storage": "available",
    }
