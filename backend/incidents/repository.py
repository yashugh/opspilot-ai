from dataclasses import asdict

from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert

from backend.database import SessionLocal
from backend.incidents.lifecycle import IncidentStatus, validate_transition
from backend.incidents.models import Incident
from backend.incidents.tables import (
    IncidentEvidence,
    IncidentHistory,
    IncidentRecord
)
from backend.monitoring.evidence import EvidenceEvent


class IncidentRepository:
    def add(
        self,
        incident: Incident,
        *,
        evidence: tuple[EvidenceEvent, ...] = ()
    ) -> Incident:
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

            session.add(IncidentHistory(
                incident_id=record.incident_id,
                previous_status=None,
                new_status=record.status,
                changed_at=record.created_at
            ))

            session.add_all(
                IncidentEvidence(
                    incident_id=record.incident_id,
                    sequence=sequence,
                    service=item.service,
                    event=item.event,
                    level=item.level,
                    message=item.message,
                    timestamp=item.timestamp
                )
                for sequence, item in enumerate(evidence, start=1)
            )

            return self._to_incident(record)

    def get_all(
        self,
        *,
        status: IncidentStatus | None = None,
        severity: str | None = None,
        service: str | None = None,
        search: str | None = None,
        limit: int = 20,
        offset: int = 0
    ) -> list[Incident]:
        query = select(IncidentRecord)

        if status is not None:
            query = query.where(IncidentRecord.status == status.value)

        if severity is not None:
            query = query.where(IncidentRecord.severity == severity)

        if service is not None:
            query = query.where(IncidentRecord.service == service)

        if search and search.strip():
            term = search.strip()

            query = query.where(
                or_(
                    IncidentRecord.title.icontains(term, autoescape=True),
                    IncidentRecord.description.icontains(term, autoescape=True),
                    IncidentRecord.request_id == term,
                    IncidentRecord.incident_id == term
                )
            )

        query = (
            query
            .order_by(
                IncidentRecord.created_at.desc(),
                IncidentRecord.incident_id.desc()
            )
            .limit(limit)
            .offset(offset)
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
        status: IncidentStatus,
        notes: str | None = None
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

            session.add(IncidentHistory(
                incident_id=incident_id,
                previous_status=current.value,
                new_status=status.value,
                notes=notes
            ))

            session.flush()

            return self._to_incident(record)

    def get_history(
        self,
        incident_id: str
    ) -> list[IncidentHistory] | None:
        with SessionLocal() as session:
            if session.get(IncidentRecord, incident_id) is None:
                return None

            query = (
                select(IncidentHistory)
                .where(IncidentHistory.incident_id == incident_id)
                .order_by(IncidentHistory.id)
            )

            return list(session.scalars(query))

    def get_evidence(
        self,
        incident_id: str
    ) -> list[IncidentEvidence] | None:
        with SessionLocal() as session:
            if session.get(IncidentRecord, incident_id) is None:
                return None

            query = (
                select(IncidentEvidence)
                .where(IncidentEvidence.incident_id == incident_id)
                .order_by(IncidentEvidence.sequence)
            )

            return list(session.scalars(query))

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