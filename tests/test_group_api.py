from uuid import uuid4

from fastapi.testclient import TestClient

from backend.incidents.models import Incident
from backend.incidents.repository import incident_repository
from backend.main import app
from backend.monitoring.evidence import EvidenceEvent

client = TestClient(app)


def record_failure():
    incident = Incident(
        request_id=uuid4().hex, service="order", title="[Lab] HTTP 503 during checkout",
        description="Synthetic checkout failed.", severity="high", status_code=503,
    )
    events = tuple(
        EvidenceEvent(service=service, event=event, level="ERROR",
                      message=event, timestamp=incident.created_at)
        for service, event in [("payment", "timeout"), ("order", "failed")]
    )
    return incident_repository.add(incident, evidence=events)


def test_groups_preserve_evidence_and_ignore_retries():
    first = record_failure()
    second = record_failure()
    incident_repository.add(first)
    response = client.get("/incident-groups")
    assert response.status_code == 200
    body = response.json()
    assert body["incident_count"] == 2
    assert body["truncated"] is False
    group, = body["groups"]
    assert group["occurrences"] == 2
    assert group["dependency"] == "payment"
    assert group["symptom"] == "timeout"
    assert set(group["incident_ids"]) == {first.incident_id, second.incident_id}
    for identifier in group["incident_ids"]:
        assert len(incident_repository.get_evidence(identifier)) == 2
        assert len(incident_repository.get_history(identifier)) == 1


def test_limit_counts_incidents_instead_of_events():
    record_failure()
    record_failure()
    body = client.get("/incident-groups?limit=1").json()
    assert body["truncated"] is True
    assert body["incident_count"] == 1
    assert body["groups"][0]["symptom"] == "timeout"


def test_groups_reject_invalid_limit():
    assert client.get("/incident-groups?limit=0").status_code == 422
