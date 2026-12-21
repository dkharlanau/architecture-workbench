import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from lab import simulate


class WorkerRaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as tmp:
            cls.report = simulate(Path(tmp))

    def test_both_workers_can_pass_an_early_check(self):
        for case in self.report["cases"].values():
            result = case["plain"]
            self.assertEqual(result["reads"], [0, 0])
            self.assertEqual(result["saved"], sorted(case["inputs"]))
            self.assertEqual(result["results"], ["saved", "saved"])

    def test_unique_key_only_rejects_one_insert(self):
        for case in self.report["cases"].values():
            result = case["unique"]
            self.assertEqual(result["reads"], [0, 0])
            self.assertCountEqual(result["results"], ["saved", "key error"])
            self.assertEqual(len(result["saved"]), 1)

    def test_guarded_insert_preserves_winner_and_classifies_loser(self):
        for name, other in (("equal", "repeat"), ("different", "conflict")):
            case = self.report["cases"][name]
            result = case["guarded"]
            self.assertCountEqual(result["results"], ["saved", other])
            winner = result["results"].index("saved")
            self.assertEqual(result["saved"], [case["inputs"][winner]])

    def test_busy_is_neither_success_nor_duplicate(self):
        self.assertEqual(self.report["lock"], {"result": "busy", "rows": 0, "retries": 0})
