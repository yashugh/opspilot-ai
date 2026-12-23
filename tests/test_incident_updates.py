import pytest
from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


@pytest.fixture
def incident_id():
    response = client.post(
        "/orders",
        json={
            "customer_id": "CUST-400",
            "amount": 99.99,
            "simulate_failure": True
        }
    )

    assert response.status_code == 503

    request_id = response.headers["X-Request-ID"]
    incidents = client.get("/incidents/").json()

    return next(
        incident["incident_id"]
        for incident in incidents
        if incident["request_id"] == request_id
    )


def test_start_investigation(incident_id):
    response = client.patch(
        f"/incidents/{incident_id}/status",
        json={"status": "investigating"}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "investigating"


def test_resolve_incident(incident_id):
    url = f"/incidents/{incident_id}/status"

    client.patch(url, json={"status": "investigating"})
    response = client.patch(url, json={"status": "resolved"})

    assert response.status_code == 200
    assert response.json()["status"] == "resolved"


def test_reopen_incident(incident_id):
    url = f"/incidents/{incident_id}/status"

    client.patch(url, json={"status": "investigating"})
    client.patch(url, json={"status": "resolved"})
    response = client.patch(url, json={"status": "open"})

    assert response.status_code == 200
    assert response.json()["status"] == "open"


def test_skip_investigation(incident_id):
    response = client.patch(
        f"/incidents/{incident_id}/status",
        json={"status": "resolved"}
    )

    assert response.status_code == 409

    result = client.get(f"/incidents/{incident_id}")
    assert result.json()["status"] == "open"


def test_unknown_status(incident_id):
    response = client.patch(
        f"/incidents/{incident_id}/status",
        json={"status": "invalid"}
    )

    assert response.status_code == 422


def test_update_missing_incident():
    response = client.patch(
        "/incidents/nonexistent/status",
        json={"status": "investigating"}
    )

    assert response.status_code == 404


def test_status_change_is_persisted(incident_id):
    response = client.patch(
        f"/incidents/{incident_id}/status",
        json={"status": "investigating"}
    )

    assert response.status_code == 200

    result = client.get(f"/incidents/{incident_id}")

    assert result.status_code == 200
    assert result.json()["status"] == "investigating"