import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from backend.incidents.grouping import group_failures


def row(identifier, seconds=0, service="payment", event="timeout", source="order"):
    return SimpleNamespace(
        incident_id=identifier,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=seconds),
        source=source,
        title="Checkout failed",
        status_code=503,
        service=service,
        event=event,
    )


class GroupingTests(unittest.TestCase):
    def test_same_failure_across_requests(self):
        groups = group_failures([row("a"), row("b", 20)])
        self.assertEqual(groups[0].incident_ids, ["a", "b"])
        self.assertEqual(groups[0].last_seen - groups[0].first_seen, timedelta(seconds=20))

    def test_multiple_events_are_one_occurrence(self):
        events = [row("a", event="called"), row("a"), row("a", service="order", event="failed")]
        self.assertEqual(group_failures(events)[0].incident_ids, ["a"])

    def test_identical_status_different_failures(self):
        events = [row("a"), row("b", event="unavailable"),
                  row("c", service="inventory", event="unavailable")]
        self.assertEqual(len(group_failures(events)), 3)

    def test_inclusive_sliding_window(self):
        groups = group_failures([row("a"), row("b", 600), row("c", 1200), row("d", 1801)])
        self.assertEqual([g.incident_ids for g in groups], [["d"], ["a", "b", "c"]])

    def test_unknowns_stay_separate(self):
        groups = group_failures([row("a", event=None), row("b", event=None)])
        self.assertEqual(len(groups), 2)
        self.assertIsNone(groups[0].symptom)

    def test_conflicting_evidence_stays_separate(self):
        groups = group_failures([row("a"), row("a", event="unavailable"), row("b")])
        self.assertEqual(len(groups), 2)
        self.assertIsNone(groups[-1].dependency)

    def test_original_api_payment_failure(self):
        groups = group_failures([row(i, source="api", event="payment_failed") for i in "ab"])
        self.assertEqual(groups[0].symptom, "payment_failed")
        self.assertEqual(groups[0].incident_ids, ["a", "b"])

    def test_different_sources_stay_separate(self):
        self.assertEqual(len(group_failures([row("a"), row("b", source="api")])), 2)

    def test_empty(self):
        self.assertEqual(group_failures([]), [])
