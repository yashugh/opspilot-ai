"""A deterministic baseline. Receives only observations, never the fault setting."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
    service: str
    symptom: str
    evidence: list[int]
    next_check: str


def diagnose(events):
    failures = [e for e in events if e["event"] in {"unavailable", "timeout"}]
    if len(failures) != 1:
        return Finding("unknown", "Insufficient evidence", [],
                       "Collect the missing dependency spans or resolve conflicting failures.")
    failure = failures[0]
    service = failure["service"]
    refs = [failure["sequence"]]
    if failure["event"] == "timeout":
        return Finding(service, "Response deadline exceeded", refs,
                       "Check downstream latency and network timing before retrying.")
    return Finding(service, "Dependency returned HTTP 503", refs,
                   "Check the dependency’s health and recent deployments.")
