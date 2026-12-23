
from threading import Lock

from backend.incidents.models import Incident


class IncidentRepository:
    def __init__(self):
        self._incidents: dict[str, Incident] = {}
        self._lock = Lock()

    def add(self, incident: Incident) -> Incident:
        with self._lock:
            existing = self._incidents.get(incident.request_id)

            if existing is not None:
                return existing

            self._incidents[incident.request_id] = incident
            return incident

    def get_all(self) -> list[Incident]:
        with self._lock:
            return sorted(
                self._incidents.values(),
                key=lambda incident: incident.created_at,
                reverse=True
            )

    def get_by_id(self, incident_id: str) -> Incident | None:
        with self._lock:
            return next(
                (
                    incident
                    for incident in self._incidents.values()
                    if incident.incident_id == incident_id
                ),
                None
            )


incident_repository = IncidentRepository()
