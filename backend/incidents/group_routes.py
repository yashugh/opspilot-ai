from dataclasses import dataclass

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import select

from backend.incidents import repository
from backend.incidents.grouping import MAX_GAP, FailureGroup, group_failures
from backend.incidents.tables import IncidentEvidence, IncidentRecord

router = APIRouter(tags=["Incident groups"])


@dataclass
class GroupResult(FailureGroup):
    occurrences: int


class GroupSummary(BaseModel):
    incident_count: int
    truncated: bool
    gap_minutes: int
    groups: list[GroupResult]


@router.get("/incident-groups", response_model=GroupSummary)
def recent_groups(limit: int = Query(default=200, ge=1, le=1000)):
    """Group the latest incidents across all statuses, including resolved incidents."""
    # Apply the limit before joining so a trace is never cut in half.
    recent = (
        select(
            IncidentRecord.incident_id,
            IncidentRecord.created_at,
            IncidentRecord.service.label("source"),
            IncidentRecord.title,
            IncidentRecord.status_code,
        )
        .order_by(IncidentRecord.created_at.desc(), IncidentRecord.incident_id.desc())
        .limit(limit + 1)
        .subquery()
    )
    query = (
        select(recent, IncidentEvidence.service, IncidentEvidence.event)
        .outerjoin(IncidentEvidence, IncidentEvidence.incident_id == recent.c.incident_id)
        .order_by(recent.c.created_at.desc(), recent.c.incident_id.desc(),
                  IncidentEvidence.sequence.desc())
    )
    with repository.SessionLocal() as session:
        rows = session.execute(query).all()

    ids = {row.incident_id for row in rows}
    truncated = len(ids) > limit
    if truncated:
        extra_id = rows[-1].incident_id
        rows = [row for row in rows if row.incident_id != extra_id]

    groups = group_failures(reversed(rows))
    return GroupSummary(
        incident_count=min(len(ids), limit),
        truncated=truncated,
        gap_minutes=int(MAX_GAP.total_seconds() // 60),
        groups=[GroupResult(**vars(group), occurrences=len(group.incident_ids)) for group in groups],
    )
