from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.incidents.lifecycle import (
    IncidentStatus,
    InvalidStatusTransition
)
from backend.incidents.models import Incident
from backend.incidents.repository import incident_repository


router = APIRouter(prefix="/incidents", tags=["Incidents"])


class StatusUpdate(BaseModel):
    status: IncidentStatus


@router.get("/", response_model=list[Incident])
def list_incidents():
    return incident_repository.get_all()


@router.get("/{incident_id}", response_model=Incident)
def get_incident(incident_id: str):
    incident = incident_repository.get_by_id(incident_id)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    return incident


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
            incident_id, request.status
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