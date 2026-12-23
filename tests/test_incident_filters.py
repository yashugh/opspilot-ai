from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.incidents.models import Incident
from backend.incidents.repository import incident_repository
from backend.main import app


client = TestClient(app)


@pytest.fixture
def sample_incidents():
    records = [
        ("payment", "Payment gateway unavailable", "high", 503),
        ("orders", "Order processing failed", "medium", 500),
        ("database", "Database connection timeout", "critical", 503)
    ]

    return [
        incident_repository.add(Incident(
            request_id=uuid4().hex,
            service=service,
            title=title,
            description=f"Failure detected in {service} service",
            severity=severity,
            status_code=code
        ))
        for service, title, severity, code in records
    ]


def test_filter_by_severity(sample_incidents):
    response = client.get("/incidents/", params={"severity": "high"})

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["service"] == "payment"


def test_filter_by_service(sample_incidents):
    response = client.get("/incidents/", params={"service": "database"})

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["severity"] == "critical"


def test_filter_by_status(sample_incidents):
    incident = sample_incidents[0]

    result = client.patch(
        f"/incidents/{incident.incident_id}/status",
        json={"status": "investigating"}
    )

    assert result.status_code == 200

    response = client.get(
        "/incidents/",
        params={"status": "investigating"}
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["incident_id"] == incident.incident_id


def test_case_insensitive_search(sample_incidents):
    response = client.get("/incidents/", params={"search": "PAYMENT"})

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["service"] == "payment"


def test_search_by_request_id(sample_incidents):
    incident = sample_incidents[1]

    response = client.get(
        "/incidents/",
        params={"search": incident.request_id}
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["incident_id"] == incident.incident_id


def test_combined_filters(sample_incidents):
    response = client.get(
        "/incidents/",
        params={"severity": "high", "service": "database"}
    )

    assert response.status_code == 200
    assert response.json() == []


def test_pagination(sample_incidents):
    first = client.get(
        "/incidents/",
        params={"limit": 2, "offset": 0}
    )
    second = client.get(
        "/incidents/",
        params={"limit": 2, "offset": 2}
    )

    assert first.status_code == 200
    assert second.status_code == 200

    assert len(first.json()) == 2
    assert len(second.json()) == 1

    first_ids = {item["incident_id"] for item in first.json()}
    second_ids = {item["incident_id"] for item in second.json()}

    assert first_ids.isdisjoint(second_ids)


def test_no_search_results(sample_incidents):
    response = client.get(
        "/incidents/",
        params={"search": "nonexistent-service"}
    )

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"severity": "unknown"},
        {"status": "unknown"}
    ]
)
def test_invalid_filters(params):
    response = client.get("/incidents/", params=params)

    assert response.status_code == 422