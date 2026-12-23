import unittest
from copy import deepcopy

from .checkouts import Result, latency, validate


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.trace = [(1, "order", "started"), (2, "inventory", "called"),
                      (3, "inventory", "unavailable"), (4, "order", "failed")]
        response = {
            "request_id": "req", "incident_id": "abc", "status": 503,
            "finding": {"service": "inventory", "evidence": [3]},
            "events": [dict(sequence=i, service=s, event=e) for i, s, e in self.trace],
        }
        self.runs = [Result("inventory", 10, response)]
        self.summary = {"incident_count": 1, "truncated": False, "groups": [
            {"dependency": "inventory", "symptom": "unavailable",
             "occurrences": 1, "incident_ids": ["abc"]}
        ]}

    def check(self):
        return validate(self.runs, self.summary, {"abc": "req"}, {"abc": self.trace}, ["abc"])

    def test_valid_run(self):
        self.assertFalse(self.check())

    def test_same_count_wrong_incident(self):
        self.summary["groups"][0]["incident_ids"] = ["xyz"]
        self.assertIn("incorrect group membership", self.check())

    def test_missing_event(self):
        self.trace.pop()
        self.assertIn("stored trace differs", self.check())

    def test_duplicate_receipt(self):
        self.runs.append(deepcopy(self.runs[0]))
        self.assertIn("reused incident ID", self.check())

    def test_percentiles(self):
        stats = latency(range(1, 101))
        self.assertEqual((stats["p95_ms"], stats["p99_ms"]), (95, 99))
