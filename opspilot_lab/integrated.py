"""Optional entry point for a migrated OpsPilot development database."""
from datetime import datetime

from backend.incidents.models import Incident
from backend.incidents.repository import incident_repository
from backend.monitoring.evidence import EvidenceEvent

from .app import app


def save_failure(request_id, events):
    incident = Incident(request_id=request_id, service="order",
                        title="[Lab] HTTP 503 during checkout",
                        description="Synthetic checkout failed in the local failure lab.",
                        severity="high", status_code=503)
    evidence = tuple(
        EvidenceEvent(
            service=item["service"], event=item["event"],
            level="INFO" if item["event"] in {"started", "called", "success"} else "ERROR",
            message=item["message"], timestamp=datetime.fromisoformat(item["timestamp"]),
        )
        for item in events
    )
    return incident_repository.add(incident, evidence=evidence).incident_id


app.state.save = save_failure
