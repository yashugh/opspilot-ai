from backend.incidents.models import Incident
from backend.incidents.repository import incident_repository
from backend.monitoring.evidence import get_events
from backend.monitoring.logger import get_logger


logger = get_logger("incidents")


def detect_incident(
    request_id: str,
    method: str,
    path: str,
    status_code: int
) -> Incident | None:
    if not 500 <= status_code < 600:
        return None

    severity = "high" if status_code == 503 else "medium"

    incident = Incident(
        request_id=request_id,
        service="api",
        title=f"HTTP {status_code} on {method} {path}",
        description=(
            f"The request to {path} failed with "
            f"HTTP status {status_code}."
        ),
        severity=severity,
        status_code=status_code
    )

    evidence = get_events()
    incident = incident_repository.add(incident, evidence=evidence)

    logger.warning(
        "Incident detected: %s (%d evidence events collected)",
        incident.incident_id,
        len(evidence),
        extra={
            "event": "incident_detected",
            "status_code": status_code
        }
    )

    return incident