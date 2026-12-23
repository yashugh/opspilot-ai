
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4


@dataclass
class Incident:
    request_id: str
    service: str
    title: str
    description: str
    severity: str
    status_code: int
    incident_id: str = field(default_factory=lambda: uuid4().hex)
    status: str = "open"
    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
