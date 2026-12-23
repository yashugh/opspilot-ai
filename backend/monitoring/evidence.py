from contextvars import ContextVar, Token
from dataclasses import dataclass
from datetime import datetime, timezone


MAX_EVENTS = 100


@dataclass(frozen=True, slots=True)
class EvidenceEvent:
    service: str
    event: str
    level: str
    message: str
    timestamp: datetime


_events: ContextVar[list[EvidenceEvent] | None] = ContextVar(
    "evidence_events", default=None
)


def start_collection() -> Token:
    return _events.set([])


def stop_collection(token: Token) -> None:
    _events.reset(token)


def record_event(
    service: str,
    event: str,
    level: str,
    message: str
) -> None:
    events = _events.get()

    if events is None or len(events) >= MAX_EVENTS:
        return

    events.append(
        EvidenceEvent(
            service=service,
            event=event,
            level=level,
            message=message,
            timestamp=datetime.now(timezone.utc)
        )
    )


def get_events() -> tuple[EvidenceEvent, ...]:
    events = _events.get()

    if events is None:
        return ()

    return tuple(events)