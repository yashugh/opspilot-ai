import pytest

from backend.incidents.lifecycle import (
    IncidentStatus,
    InvalidStatusTransition,
    validate_transition
)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (IncidentStatus.OPEN, IncidentStatus.INVESTIGATING),
        (IncidentStatus.INVESTIGATING, IncidentStatus.RESOLVED),
        (IncidentStatus.RESOLVED, IncidentStatus.OPEN)
    ]
)
def test_valid_status_transition(current, target):
    validate_transition(current, target)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (IncidentStatus.OPEN, IncidentStatus.RESOLVED),
        (IncidentStatus.OPEN, IncidentStatus.OPEN),
        (IncidentStatus.INVESTIGATING, IncidentStatus.OPEN),
        (IncidentStatus.INVESTIGATING, IncidentStatus.INVESTIGATING),
        (IncidentStatus.RESOLVED, IncidentStatus.INVESTIGATING),
        (IncidentStatus.RESOLVED, IncidentStatus.RESOLVED)
    ]
)
def test_invalid_status_transition(current, target):
    with pytest.raises(InvalidStatusTransition):
        validate_transition(current, target)