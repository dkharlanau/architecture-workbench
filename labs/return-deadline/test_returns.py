from contextlib import closing
from pathlib import Path
import json
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import lab


class ReturnTests(unittest.TestCase):
    def setUp(self):
        self.clock = json.loads((Path(__file__).resolve().parents[2] /
                                 "factory/cases.json").read_text())["returns"]["clock"]

    def paths(self, **changes):
        with TemporaryDirectory() as folder:
            return lab.simulate(Path(folder), dict(self.clock, **changes))["paths"]

    def test_same_final_balance_different_deadline_result(self):
        results = self.paths()
        for name, minute, count in [("relay", 3, 2), ("scan", 10, 0)]:
            row = results[name]
            self.assertEqual(row["entries"], [
                dict(id="R1", order_id="O7", cents=1200, minute=minute),
                dict(id="R2", order_id="O7", cents=800, minute=minute)])
            self.assertEqual(row["on_time"], count)
            self.assertEqual(row["cents"], 2000)
            self.assertEqual(row["first"], ["saved", "saved"])
            self.assertEqual(row["retry"], ["repeat", "repeat"])
            self.assertEqual(row["changed_amount"], "conflict")
            self.assertEqual(row["remaining"], 0)

    def test_cutoff_includes_the_last_minute(self):
        for due, expected in [(2, [0, 0]), (3, [2, 0]), (9, [2, 0]), (10, [2, 2])]:
            paths = self.paths(due=due)
            self.assertEqual([paths[k]["on_time"] for k in ("relay", "scan")], expected)

    def test_slow_relay_can_lose_to_early_scan(self):
        paths = self.paths(starts={"PAT-001": 4, "PAT-003": 3})
        self.assertEqual(paths["relay"]["on_time"], 0)
        self.assertEqual(paths["scan"]["on_time"], 2)

    def test_scan_finds_only_missing_returns_and_stops_on_a_dispute(self):
        with closing(sqlite3.connect(":memory:")) as db:
            lab.approve(db, False)
            db.execute("CREATE TABLE credits AS SELECT * FROM approvals WHERE id='R1'")
            self.assertEqual(lab.pending(db, db, False), [("R2", "O7", 800)])
            db.execute("UPDATE credits SET cents=1")
            with self.assertRaisesRegex(ValueError, "Disputed credit R1"):
                lab.pending(db, db, False)
