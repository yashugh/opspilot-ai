from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from backend.incidents.lifecycle import IncidentStatus
from backend.incidents.models import Incident
from backend.incidents.repository import incident_repository
from backend.incidents.tables import IncidentHistory
from backend.main import app


client = TestClient(app)


@pytest.fixture
def incident():
    return incident_repository.add(Incident(
        request_id=uuid4().hex,
        service="api",
        title="HTTP 503 on POST /orders",
        description="Payment gateway unavailable",
        severity="high",
        status_code=503
    ))


def history(incident):
    response = client.get(f"/incidents/{incident.incident_id}/history")
    assert response.status_code == 200
    return response.json()


def test_opening_event_is_not_duplicated(incident):
    incident_repository.add(incident)
    entries = history(incident)
    assert len(entries) == 1
    assert entries[0]["previous_status"] is None
    assert entries[0]["new_status"] == "open"
    assert entries[0]["incident_id"] == incident.incident_id


def test_resolution_note_survives_reopening(incident):
    url = f"/incidents/{incident.incident_id}/status"
    for payload in [
        {"status": "investigating"},
        {"status": "resolved", "notes": "  Restored gateway connectivity.  "},
        {"status": "open"}
    ]:
        assert client.patch(url, json=payload).status_code == 200

    entries = history(incident)
    assert [(e["previous_status"], e["new_status"]) for e in entries] == [
        (None, "open"),
        ("open", "investigating"),
        ("investigating", "resolved"),
        ("resolved", "open")
    ]
    assert entries[2]["notes"] == "Restored gateway connectivity."
    assert entries[3]["notes"] is None
    assert all(e["changed_at"] for e in entries)


def test_rejected_transition_leaves_no_history(incident):
    url = f"/incidents/{incident.incident_id}/status"
    before = history(incident)
    assert client.patch(url, json={"status": "resolved"}).status_code == 409
    assert history(incident) == before


@pytest.mark.parametrize("notes", ["   ", "x" * 2001])
def test_invalid_notes_do_not_change_history(incident, notes):
    url = f"/incidents/{incident.incident_id}/status"
    payload = {"status": "investigating", "notes": notes}
    assert client.patch(url, json=payload).status_code == 422
    assert len(history(incident)) == 1


def test_unknown_incident_history():
    assert client.get(f"/incidents/{uuid4().hex}/history").status_code == 404


def test_history_failure_rolls_back_status(incident):
    def fail_insert(mapper, connection, target):
        raise RuntimeError("Simulated history write failure")

    event.listen(IncidentHistory, "before_insert", fail_insert)
    try:
        with pytest.raises(RuntimeError, match="Simulated history write failure"):
            incident_repository.update_status(
                incident.incident_id, IncidentStatus.INVESTIGATING
            )
    finally:
        event.remove(IncidentHistory, "before_insert", fail_insert)

    assert incident_repository.get_by_id(incident.incident_id).status == "open"
    assert len(history(incident)) == 1
