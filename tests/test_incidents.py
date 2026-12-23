
from fastapi.testclient import TestClient

from backend.main import app
from backend.incidents.detector import detect_incident
from backend.incidents.repository import IncidentRepository
from backend.incidents.models import Incident


client = TestClient(app)


def test_failed_order_creates_incident():
    response = client.post(
        "/orders",
        json={
            "customer_id": "CUST-100",
            "amount": 79.99,
            "simulate_failure": True
        }
    )

    assert response.status_code == 503

    request_id = response.headers["X-Request-ID"]
    incidents = client.get("/incidents/").json()

    incident = next(
        item for item in incidents
        if item["request_id"] == request_id
    )

    assert incident["status_code"] == 503
    assert incident["severity"] == "high"
    assert incident["status"] == "open"


def test_successful_order_does_not_create_incident():
    response = client.post(
        "/orders",
        json={
            "customer_id": "CUST-101",
            "amount": 39.99
        }
    )

    assert response.status_code == 201

    request_id = response.headers["X-Request-ID"]
    incidents = client.get("/incidents/").json()

    assert not any(
        item["request_id"] == request_id
        for item in incidents
    )


def test_get_incident_by_id():
    response = client.post(
        "/orders",
        json={
            "customer_id": "CUST-102",
            "amount": 49.99,
            "simulate_failure": True
        }
    )

    assert response.status_code == 503

    request_id = response.headers["X-Request-ID"]
    incidents = client.get("/incidents/").json()

    incident = next(
        item for item in incidents
        if item["request_id"] == request_id
    )

    result = client.get(
        f"/incidents/{incident['incident_id']}"
    )

    assert result.status_code == 200
    assert result.json()["request_id"] == request_id


def test_incident_not_found():
    response = client.get("/incidents/nonexistent")

    assert response.status_code == 404


def test_client_error_is_not_an_incident():
    assert detect_incident(
        "test-request", "POST", "/orders", 400
    ) is None


def test_duplicate_incident_prevention():
    repository = IncidentRepository()

    incident = Incident(
        request_id="duplicate-request",
        service="api",
        title="Service unavailable",
        description="Test incident",
        severity="high",
        status_code=503
    )

    repository.add(incident)
    repository.add(incident)

    assert len(repository.get_all()) == 1
