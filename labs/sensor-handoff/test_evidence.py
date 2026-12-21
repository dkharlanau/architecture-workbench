"""Offline regression checks for the captured runs. No broker connections."""
import json
from pathlib import Path
import unittest

from probe import verify, READING, EVENT, CONTROL

ROOT = Path(__file__).parent / "evidence"


class Evidence(unittest.TestCase):
    def read(self, name):
        report = json.loads((ROOT / (name + ".json")).read_text())
        self.assertEqual(report["reading"], READING)
        return report

    def test_individual_runs(self):
        versions = (ROOT / "versions.log").read_text()
        for broker in ("hivemq", "rabbitmq", "kafka"):
            with self.subTest(broker=broker):
                report = self.read(broker)
                self.assertEqual(report["broker"], broker)
                self.assertIn(report["server"], versions)
                cases = report["cases"]
                verify(cases)
                for row in cases.values():
                    self.assertEqual(row["values"], [READING["celsius"]] * row["saved"])
                cases["early"]["saved"] = 1
                with self.assertRaises(RuntimeError):
                    verify(cases)

    def test_retry_and_expiration(self):
        kafka = self.read("kafka")["cases"]
        self.assertEqual(kafka["lost"]["offsets_read"], [0, 0])
        self.assertEqual(kafka["expiry"]["earliest_offset"], 1)
        self.assertEqual(kafka["expiry"]["offsets_read"], [1])
        self.assertEqual(self.read("rabbitmq")["cases"]["lost"]["redelivered"], [False, True])
        mqtt = self.read("hivemq")["cases"]
        self.assertEqual(mqtt["lost"]["duplicate_flag"], [False, True])
        self.assertEqual(mqtt["expiry"]["session_resumed"], [False, True])

    def test_bridge(self):
        cases = self.read("bridge")["cases"]
        for case, count in (("normal", 1), ("early", 0), ("lost", 2)):
            row = cases[case]
            self.assertEqual(row["mqtt"], [EVENT] * max(1, count) + [CONTROL])
            self.assertEqual(row["kafka"], [EVENT] * count + [CONTROL])
            self.assertEqual(row["offsets"], list(range(count + 1)))
            self.assertEqual(row["rows"], [[EVENT, "sensor-17", 21.5]] if count else [])
        self.assertEqual(cases["lost"]["dup"], [False, True, False])
