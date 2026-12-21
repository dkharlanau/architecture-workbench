from contextlib import closing
from copy import deepcopy
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from lab import deliver, history, open_register, replay, simulate


class ReplayTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.target = self.root / "register.db"

    def test_dual_reader_recovers_only_the_missing_approval(self):
        result = simulate(self.root)
        self.assertEqual(result["approved"], {"P1": 2, "P2": 4, "P3": 1})
        for name, feed in result["feeds"].items():
            with self.subTest(feed=name):
                old, mixed, restart = (feed[key] for key in ("old", "mixed", "restart"))
                self.assertEqual(old["before"]["saved"], {"P1": 2})
                self.assertEqual(old["held"], ["P3"])
                self.assertEqual(old["missing"], ["P2"])
                self.assertEqual(mixed["before"]["saved"], {"P1": 2, "P3": 1})
                self.assertEqual(mixed["backfill"], {"P2": "created"})
                self.assertEqual(mixed["after"]["saved"], result["approved"])
                self.assertEqual(restart["after"], mixed["after"])
                self.assertFalse(restart["backfill"])
                self.assertFalse(restart["held"])
                self.assertNotIn("created", [step["result"] for step in restart["trace"]])

    def test_row_journal_follows_the_real_write_and_rollback(self):
        path = self.root / "source.db"
        approved, cut, feeds = history(path)
        self.assertEqual(cut, {"events": 3, "cdc": 6})
        self.assertEqual(len(feeds["events"]), 4)
        self.assertEqual(len(feeds["cdc"]), 8)
        self.assertEqual(feeds["cdc"][0]["after"], {"state": "draft", "qty": 2})
        self.assertEqual(feeds["cdc"][5]["after"], {"state": "approved", "box_count": 1})
        self.assertNotIn("P4", approved)
        with closing(sqlite3.connect(path)) as db:
            db.execute("INSERT INTO source VALUES ('T', 9, 'draft')")
            self.assertEqual(db.execute("SELECT count(*) FROM changes").fetchone()[0], 9)
            db.rollback()
            self.assertEqual(db.execute("SELECT count(*) FROM changes").fetchone()[0], 8)

    def test_complete_mixed_history_in_reverse_order_needs_no_backfill(self):
        approved, limits, feeds = history(self.root / "source.db")
        for name, rows in feeds.items():
            report = replay(self.root / (name + ".db"), name, reversed(rows), approved, limits[name])
            self.assertFalse(report["held"])
            self.assertFalse(report["missing"])
            self.assertEqual(report["before"]["saved"], approved)
            self.assertEqual(report["trace"][0]["result"], "later batch")

    def test_bad_payload_stays_on_hold_even_with_repair_enabled(self):
        approved, cut, feeds = history(self.root / "source.db")
        for field, value in (("version", 3), ("version", True), ("body", {}),
                             ("body", {"quantity": {"value": 1, "unit": "kg"}}),
                             ("body", {"quantity": {"value": True, "unit": "box"}}),
                             ("body", {"quantity": {"value": 9, "unit": "box"}})):
            rows = deepcopy(feeds["events"])
            rows[2][field] = value
            report = replay(self.target, "events", rows, approved, cut["events"], repair=True)
            self.assertEqual(report["held"], ["P3"])
            self.assertEqual(report["after"]["gaps"], ["P3"])
            self.assertFalse(report["backfill"])

    def test_a_draft_never_authorises_a_task_and_a_late_record_cannot_cross_the_cut(self):
        approved, cut, feeds = history(self.root / "source.db")
        rows = [feeds["cdc"][2], dict(feeds["cdc"][7], id="P2")]
        report = replay(self.target, "cdc", rows, approved, cut["cdc"])
        self.assertEqual([r["result"] for r in report["trace"]], ["draft", "later batch"])
        self.assertEqual(report["after"]["saved"], {})

    def test_existing_conflict_is_never_overwritten_by_repair(self):
        approved, cut, feeds = history(self.root / "source.db")
        with closing(open_register(self.target)) as db:
            deliver(db, "P2", 9)
            deliver(db, "other", 5)
        rows = [r for r in feeds["events"] if r["id"] != "P2"]
        report = replay(self.target, "events", rows, approved, cut["events"], repair=True)
        self.assertEqual(report["after"]["conflicts"], {"P2": "Warehouse lead"})
        self.assertEqual(report["after"]["saved"]["P2"], 9)
        self.assertEqual(report["after"]["extra"], ["other"])
        self.assertEqual(report["backfill"], {})
