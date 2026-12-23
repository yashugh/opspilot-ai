import unittest

from benchmarks.repeat import EXPECTED, ORDER, report


def sample(level):
    return dict(concurrency=level, passed=True, errors={}, requests=400,
                stored_incidents=300, stored_events=1600, groups=EXPECTED[::-1],
                completed_per_second=10, elapsed_seconds=40,
                all=dict(n=400, mean_ms=95, p95_ms=111, p99_ms=120),
                by_scenario={k: dict(n=100, p95_ms=50)
                             for k in ("healthy", "inventory", "payment", "slow")})


class RepeatTests(unittest.TestCase):
    def setUp(self):
        self.runs = [sample(c) for c in ORDER]

    def test_median_resists_outlier(self):
        self.runs[0]["completed_per_second"] = 90
        self.assertIn("| 1 | 3 | 10.00 | 10.00–90.00 |", report(self.runs, "test"))

    def test_partial_run(self):
        with self.assertRaises(ValueError):
            report(self.runs[:-1], "test")

    def test_missing_evidence(self):
        self.runs[-1]["stored_events"] -= 1
        with self.assertRaises(ValueError):
            report(self.runs, "test")

    def test_wrong_group(self):
        self.runs[1]["groups"] = [["other", "timeout", 300]]
        with self.assertRaises(ValueError):
            report(self.runs, "test")
