from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from backend.incidents.lifecycle import (
    IncidentStatus,
    InvalidStatusTransition
)
from backend.incidents.models import Incident
from backend.incidents.repository import incident_repository


router = APIRouter(prefix="/incidents", tags=["Incidents"])


class StatusUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    status: IncidentStatus
    notes: str | None = Field(default=None, min_length=1, max_length=2000)


class HistoryEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: str
    previous_status: IncidentStatus | None
    new_status: IncidentStatus
    notes: str | None
    changed_at: datetime


class EvidenceEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    incident_id: str
    sequence: int
    service: str
    event: str
    level: str
    message: str
    timestamp: datetime


@router.get("/", response_model=list[Incident])
def list_incidents(
    status: IncidentStatus | None = None,
    severity: Literal["low", "medium", "high", "critical"] | None = None,
    service: Annotated[str | None, Query(max_length=100)] = None,
    search: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0
):
    return incident_repository.get_all(
        status=status,
        severity=severity,
        service=service,
        search=search,
        limit=limit,
        offset=offset
    )


@router.get("/{incident_id}", response_model=Incident)
def get_incident(incident_id: str):
    incident = incident_repository.get_by_id(incident_id)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    return incident


@router.get(
    "/{incident_id}/history",
    response_model=list[HistoryEntry],
    responses={404: {"description": "Incident not found"}}
)
def get_incident_history(incident_id: str):
    history = incident_repository.get_history(incident_id)

    if history is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    return history


@router.get(
    "/{incident_id}/evidence",
    response_model=list[EvidenceEntry],
    responses={404: {"description": "Incident not found"}}
)
def get_incident_evidence(incident_id: str):
    evidence = incident_repository.get_evidence(incident_id)

    if evidence is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    return evidence


@router.patch(
    "/{incident_id}/status",
    response_model=Incident,
    responses={
        404: {"description": "Incident not found"},
        409: {"description": "Invalid status transition"}
    }
)
def update_incident_status(
    incident_id: str,
    request: StatusUpdate
):
    try:
        incident = incident_repository.update_status(
            incident_id,
            request.status,
            notes=request.notes
        )
    except InvalidStatusTransition as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    return incident