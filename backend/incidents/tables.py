from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text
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