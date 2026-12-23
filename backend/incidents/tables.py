from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class IncidentRecord(Base):
    __tablename__ = "incidents"

    incident_id: Mapped[str] = mapped_column(
        String(32), primary_key=True
    )
    request_id: Mapped[str] = mapped_column(
        String(64), unique=True
    )
    service: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(20))
    status_code: Mapped[int]
    status: Mapped[str] = mapped_column(
        String(20), default="open"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    __table_args__ = (
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_incidents_severity"
        ),
        CheckConstraint(
            "status IN ('open', 'investigating', 'resolved')",
            name="ck_incidents_status"
        ),
        CheckConstraint(
            "status_code BETWEEN 500 AND 599",
            name="ck_incidents_status_code"
        ),
        Index("ix_incidents_created_at", "created_at"),
        Index("ix_incidents_status_created_at", "status", "created_at")
    )


class IncidentHistory(Base):
    __tablename__ = "incident_history"

    id: Mapped[int] = mapped_column(
        Identity(), primary_key=True
    )
    incident_id: Mapped[str] = mapped_column(
        ForeignKey("incidents.incident_id")
    )
    previous_status: Mapped[str | None] = mapped_column(String(20))
    new_status: Mapped[str] = mapped_column(String(20))
    notes: Mapped[str | None] = mapped_column(Text)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "previous_status IS NULL OR "
            "previous_status IN ('open', 'investigating', 'resolved')",
            name="ck_history_previous_status"
        ),
        CheckConstraint(
            "new_status IN ('open', 'investigating', 'resolved')",
            name="ck_history_new_status"
        ),
        CheckConstraint(
            "previous_status IS NULL OR previous_status <> new_status",
            name="ck_history_status_change"
        ),
        Index(
            "ix_history_incident_changed_at",
            "incident_id",
            "changed_at"
        )
    )


class IncidentEvidence(Base):
    __tablename__ = "incident_evidence"

    incident_id: Mapped[str] = mapped_column(
        ForeignKey("incidents.incident_id"),
        primary_key=True
    )
    sequence: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=False
    )
    service: Mapped[str] = mapped_column(String(100))
    event: Mapped[str] = mapped_column(String(100))
    level: Mapped[str] = mapped_column(String(10))
    message: Mapped[str] = mapped_column(Text)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    __table_args__ = (
        CheckConstraint(
            "sequence >= 1",
            name="ck_evidence_positive_sequence"
        ),
        CheckConstraint(
            "level IN ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')",
            name="ck_evidence_log_level"
        )
    )