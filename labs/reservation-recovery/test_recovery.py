from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from lab import advance, case, prepare, reverse, run_saga, simulate, snapshot, transaction


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.path = self.root / "fresh"
        prepare(self.path)

    def test_both_routes_preserve_the_other_hold_and_bound_the_refund(self):
        report = simulate(self.root)
        waiting = report["before_intervention"]
        self.assertEqual((waiting["manual"]["available"], waiting["manual"]["owner"]),
                         (7, "Fulfilment lead"))
        self.assertEqual((waiting["saga"]["available"], waiting["saga"]["owner"]),
                         (9, "Payments team"))
        self.assertEqual([r["outstanding_cents"] for r in waiting.values()], [12000, 12000])
        for mode, rows in report["runs"].items():
            with self.subTest(mode=mode):
                self.assertEqual([r["available"] for r in rows], [7, 9, 9, 9, 9, 9])
                self.assertTrue(all(r["held"]["R-18"] == 1 for r in rows))
                self.assertEqual([r["outstanding_cents"] for r in rows],
                                 [12000, 12000, 12000, 12000, 0, 0])
                self.assertEqual([r["refunds"] for r in rows], [0, 0, 0, 0, 1, 1])
                self.assertEqual([r["releases"] for r in rows], [0, 1, 1, 1, 1, 1])
                self.assertEqual(rows[2]["owner"], "Payments team")
                self.assertEqual(rows[-2]["owner"], "Payments team")
                self.assertIsNone(rows[-1]["owner"])
                self.assertEqual(rows[-1]["step"], "closed")

    def test_operator_cannot_skip_a_step(self):
        before = snapshot(self.path)
        with self.assertRaises(ValueError):
            advance(self.path, "refund")
        self.assertEqual(snapshot(self.path), before)
        advance(self.path, "release")
        self.assertEqual(case(self.path), ("refund", "Payments team"))
        self.assertEqual(snapshot(self.path)["refunds"], 0)

    def test_worker_stops_on_rejection_and_new_process_resumes_after_lost_reply(self):
        first = list(run_saga(self.path, fail_refund=True))
        self.assertEqual([row["action"] for row in first], ["release", "refund"])
        self.assertEqual(snapshot(self.path)["outstanding_cents"], 12000)
        self.assertEqual(len(list(run_saga(self.path, lose_reply=True))), 1)
        self.assertEqual(case(self.path), ("refund", "Payments team"))
        self.assertEqual(snapshot(self.path)["refunds"], 1)
        script = ("import json,sys,lab; from pathlib import Path; "
                  "print(json.dumps(list(lab.run_saga(Path(sys.argv[1])))))")
        resumed = json.loads(subprocess.check_output([sys.executable, "-B", "-c", script, str(self.path)],
                                                     cwd=Path(__file__).parent))
        self.assertEqual([r["result"] for r in resumed], ["already saved"])
        self.assertEqual(case(self.path), ("closed", None))
        self.assertEqual(list(run_saga(self.path)), [])
        self.assertEqual(snapshot(self.path)["refunds"], 1)

    def test_lost_stock_reply_and_repeated_cancellation(self):
        self.assertEqual(advance(self.path, lose_reply=True), ("release", "reply lost"))
        self.assertEqual(snapshot(self.path)["available"], 9)
        self.assertEqual(case(self.path), ("release", "Fulfilment lead"))
        self.assertEqual([r["result"] for r in run_saga(self.path)], ["already saved", "saved"])
        closed = snapshot(self.path)
        for _ in range(3):
            for step in ("release", "refund"):
                self.assertEqual(reverse(self.path, step), "already saved")
        self.assertEqual(snapshot(self.path), closed)

    def test_missing_original_and_mismatched_amount_never_close_the_case(self):
        with self.assertRaisesRegex(ValueError, "Missing original"):
            reverse(self.path, "release", "unknown")
        advance(self.path)
        with transaction(self.path, "payments") as db:
            db.execute("INSERT INTO reversal VALUES ('R-17', 100)")
        with self.assertRaisesRegex(ValueError, "Conflicting reversal"):
            list(run_saga(self.path))
        self.assertEqual(snapshot(self.path)["outstanding_cents"], 11900)
        self.assertEqual(case(self.path), ("refund", "Payments team"))
