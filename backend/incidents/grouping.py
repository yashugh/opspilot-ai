"""Build a recent failure summary without changing individual incident records."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import groupby

MAX_GAP = timedelta(minutes=10)

# These are observations, not claims about the underlying cause.
SIGNALS = {
    ("inventory", "unavailable"),
    ("inventory", "timeout"),
    ("payment", "unavailable"),
    ("payment", "timeout"),
    ("payment", "payment_failed"),
}


@dataclass
class FailureGroup:
    source: str
    status_code: int
    dependency: str | None
    symptom: str | None
    first_seen: datetime
    last_seen: datetime
    incident_ids: list[str]


def group_failures(rows):
    """Rows must be ordered by creation time, incident ID, then event sequence."""

    groups = []
    latest = {}
    for incident_id, events in groupby(rows, key=lambda row: row.incident_id):
        first = next(events)
        signals = {(first.service, first.event)}
        signals.update((row.service, row.event) for row in events)
        signals &= SIGNALS

        # Unknown or contradictory evidence stays separate, even for identical 503s.
        signal = signals.pop() if len(signals) == 1 else None
        key = (first.source, first.title, first.status_code, signal)
        group = latest.get(key) if signal else None

        if group is None or first.created_at - group.last_seen > MAX_GAP:
            dependency, symptom = signal or (None, None)
            group = FailureGroup(
                first.source, first.status_code, dependency, symptom,
                first.created_at, first.created_at, [incident_id]
            )
            groups.append(group)
            if signal:
                latest[key] = group
        else:
            group.last_seen = first.created_at
            group.incident_ids.append(incident_id)

    return sorted(groups, key=lambda g: (g.last_seen, g.incident_ids[-1]), reverse=True)
