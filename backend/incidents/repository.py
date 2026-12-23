from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from backend.database import SessionLocal
from backend.incidents.lifecycle import IncidentStatus, validate_transition
from backend.incidents.models import Incident
from backend.incidents.tables import IncidentRecord


class IncidentRepository:
    def add(self, incident: Incident) -> Incident:
        statement = (
            insert(IncidentRecord)
            .values(**asdict(incident))
            .on_conflict_do_nothing(
                index_elements=[IncidentRecord.request_id]
            )
            .returning(IncidentRecord)
        )

        with SessionLocal.begin() as session:
            record = session.scalar(statement)

            if record is None:
                query = select(IncidentRecord).where(
                    IncidentRecord.request_id == incident.request_id
                )
                record = session.execute(query).scalar_one()

            return self._to_incident(record)

    def get_all(self) -> list[Incident]:
        query = select(IncidentRecord).order_by(
            IncidentRecord.created_at.desc(),
            IncidentRecord.incident_id.desc()
        )

        with SessionLocal() as session:
            records = session.scalars(query)
            return [self._to_incident(record) for record in records]

    def get_by_id(self, incident_id: str) -> Incident | None:
        with SessionLocal() as session:
            record = session.get(IncidentRecord, incident_id)

            if record is None:
                return None

            return self._to_incident(record)

    def update_status(
        self,
        incident_id: str,
        status: IncidentStatus
    ) -> Incident | None:
        with SessionLocal.begin() as session:
            record = session.get(
                IncidentRecord,
                incident_id,
                with_for_update=True
            )

            if record is None:
                return None

            current = IncidentStatus(record.status)
            validate_transition(current, status)

            record.status = status.value
            session.flush()

            return self._to_incident(record)

    @staticmethod
    def _to_incident(record: IncidentRecord) -> Incident:
        return Incident(
            incident_id=record.incident_id,
            request_id=record.request_id,
            service=record.service,
            title=record.title,
            description=record.description,
            severity=record.severity,
            status_code=record.status_code,
            status=record.status,
            created_at=record.created_at
        )


incident_repository = IncidentRepository()