from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from backend.main import app
from backend.incidents import repository
from backend.incidents.models import Incident
from backend.incidents.repository import incident_repository
from backend.incidents.tables import (
    IncidentEvidence,
    IncidentHistory,
    IncidentRecord,
)
from backend.monitoring.evidence import EvidenceEvent


client = TestClient(app)


@pytest.fixture
def failed_order():
    response = client.post(
        "/orders",
        json={
            "customer_id": "CUST-600",
            "amount": 89.99,
            "simulate_failure": True,
        },
    )

    assert response.status_code == 503

    request_id = response.headers["X-Request-ID"]
    response = client.get("/incidents/", params={"search": request_id})

    assert response.status_code == 200

    incidents = response.json()
    assert len(incidents) == 1

    return incidents[0]


def get_evidence(incident_id):
    response = client.get(f"/incidents/{incident_id}/evidence")
    assert response.status_code == 200
    return response.json()


def test_failed_order_stores_evidence(failed_order):
    evidence = get_evidence(failed_order["incident_id"])

    assert len(evidence) == 4
    assert all(
        entry["incident_id"] == failed_order["incident_id"]
        for entry in evidence
    )


def test_evidence_preserves_execution_order(failed_order):
    evidence = get_evidence(failed_order["incident_id"])

    assert [entry["sequence"] for entry in evidence] == [1, 2, 3, 4]

    assert [entry["event"] for entry in evidence] == [
        "order_started",
        "payment_started",
        "payment_failed",
        "order_failed",
    ]


def test_payment_failure_contains_error_details(failed_order):
    evidence = get_evidence(failed_order["incident_id"])

    failure = next(
        entry for entry in evidence
        if entry["event"] == "payment_failed"
    )

    assert failure["level"] == "ERROR"
    assert "unavailable" in failure["message"].lower()
    assert failure["timestamp"]


def test_unknown_incident_returns_404():
    response = client.get(f"/incidents/{uuid4().hex}/evidence")

    assert response.status_code == 404


def test_incident_without_evidence_returns_empty_list():
    incident = incident_repository.add(
        Incident(
            request_id=uuid4().hex,
            service="api",
            title="Unexpected server error",
            description="No service events were captured.",
            severity="high",
            status_code=500,
        )
    )

    assert get_evidence(incident.incident_id) == []


def test_duplicate_incident_preserves_original_evidence(failed_order):
    incident_id = failed_order["incident_id"]
    incident = incident_repository.get_by_id(incident_id)

    assert incident is not None

    original = get_evidence(incident_id)
    assert len(original) == 4

    duplicate = incident_repository.add(incident)

    assert duplicate.incident_id == incident_id
    assert get_evidence(incident_id) == original


def test_evidence_failure_rolls_back_incident():
    incident = Incident(
        request_id=uuid4().hex,
        service="payment",
        title="Payment gateway unavailable",
        description="Payment processing failed.",
        severity="high",
        status_code=503,
    )

    evidence = EvidenceEvent(
        service="payment",
        event="payment_failed",
        level="ERROR",
        message="Payment gateway is unavailable",
        timestamp=incident.created_at,
    )

    def fail_insert(mapper, connection, target):
        raise RuntimeError("Simulated evidence write failure")

    event.listen(IncidentEvidence, "before_insert", fail_insert)

    try:
        with pytest.raises(
            RuntimeError, match="Simulated evidence write failure"
        ):
            incident_repository.add(incident, evidence=(evidence,))
    finally:
        event.remove(IncidentEvidence, "before_insert", fail_insert)

    with repository.SessionLocal() as session:
        assert session.get(IncidentRecord, incident.incident_id) is None

        history = select(IncidentHistory).where(
            IncidentHistory.incident_id == incident.incident_id
        )

        assert session.scalar(history) is None