
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def test_home():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["project"] == "OpsPilot AI"
    assert response.json()["version"] == "0.1.0"


def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["service"] == "opspilot-backend"


def test_invalid_endpoint():
    response = client.get("/invalid")

    assert response.status_code == 404
