import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from .app import app
from .diagnosis import diagnose


class LabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        services = {}
        for name in ("inventory", "payment"):
            proc = stack.enter_context(subprocess.Popen(
                [sys.executable, str(Path(__file__).with_name("worker.py")), "127.0.0.1", "0"],
                stdout=subprocess.PIPE, text=True))
            stack.callback(proc.terminate)
            services[name] = f"http://127.0.0.1:{int(proc.stdout.readline())}"
        stack.enter_context(patch.object(app.state, "services", services))
        stack.enter_context(patch.object(app.state, "save", None))
        cls.client = stack.enter_context(TestClient(app))

    def scenario(self, fault):
        response = self.client.post("/runs", json={"fault": fault})
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_inventory_stops_checkout(self):
        result = self.scenario("inventory")
        self.assertEqual(result["finding"]["service"], "inventory")
        self.assertNotIn("payment", [e["service"] for e in result["events"]])

    def test_same_status_different_evidence(self):
        for fault, symptom in (("payment", "unavailable"), ("slow", "timeout")):
            result = self.scenario(fault)
            self.assertEqual(result["status"], 503)
            self.assertEqual(result["finding"]["evidence"], [5])
            self.assertEqual(result["events"][4]["event"], symptom)

    def test_recovery(self):
        save = Mock(return_value="test-id")
        with patch.object(app.state, "save", save):
            failed = self.scenario("payment")
            control = self.scenario("healthy")
        save.assert_called_once_with(failed["request_id"], failed["events"])
        self.assertEqual(control["status"], 201)
        self.assertIsNone(control["finding"])

    def test_concurrent_runs(self):
        with ThreadPoolExecutor(4) as pool:
            runs = list(pool.map(self.scenario, ["healthy", "inventory", "payment", "healthy"]))
        self.assertEqual(len({r["request_id"] for r in runs}), 4)
        self.assertEqual([r["status"] for r in runs], [201, 503, 503, 201])

    def test_insufficient_evidence(self):
        result = self.scenario("inventory")
        self.assertEqual(diagnose(result["events"][-1:]).service, "unknown")

    def test_invalid_scenario(self):
        self.assertEqual(self.client.post("/runs", json={"fault": "other"}).status_code, 422)
