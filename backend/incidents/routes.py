
from fastapi import APIRouter, HTTPException

from backend.incidents.models import Incident
from backend.incidents.repository import incident_repository


router = APIRouter(prefix="/incidents", tags=["Incidents"])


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
