from pathlib import Path
import tempfile
import unittest
from lab import EXPORT, OWNER, deliver, open_register, reconcile, simulate, snapshot


class PickupTests(unittest.TestCase):
    def test_repeat_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = simulate(Path(tmp))
        self.assertEqual(result["duplicate"], "repeat")
        self.assertEqual(result["before"]["missing"], ["P2"])
        self.assertEqual(result["first_pass"], {"P2": "created", "P3": "conflict"})
        self.assertEqual(result["after"], {"correct": 2, "missing": [],
                                          "conflicts": ["P3"], "exceptions": {"P3": OWNER}})
        self.assertEqual(result["second_pass"], {"P3": "conflict"})
        self.assertEqual(result["restart"], result["after"])

    def test_never_replace_disputed_quantity(self):
        db = open_register(":memory:")
        self.addCleanup(db.close)
        deliver(db, "P3", 9)
        for _ in range(2):
            reconcile(db, EXPORT)
        self.assertEqual(db.execute("SELECT units FROM pickups WHERE id='P3'").fetchone(), (9,))
        self.assertEqual(db.execute("SELECT * FROM exceptions").fetchall(), [("P3", 1, 9, OWNER)])

    def test_complete_batch_needs_no_work(self):
        db = open_register(":memory:")
        self.addCleanup(db.close)
        for key, units in EXPORT.items():
            deliver(db, key, units)
        self.assertEqual(reconcile(db, EXPORT), {})
        self.assertEqual(snapshot(db, EXPORT)["correct"], 3)

    def test_disputed_release_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = simulate(Path(tmp))
        self.assertEqual([row["result"] for row in report["release"]["steps"]],
                         ["held", "denied", "approved", "released", "already released"])
        self.assertEqual([row["count"] for row in report["release"]["steps"]], [0, 0, 0, 1, 1])
        self.assertEqual(report["release"]["history"], {
            "expected": 1, "observed": 9, "approved_by": OWNER, "released": 1})

    def test_decision_is_required_and_immutable(self):
        from lab import approve, release
        db = open_register(":memory:")
        self.addCleanup(db.close)
        self.assertEqual(release(db, "P3"), "held")
        deliver(db, "P3", 9)
        self.assertEqual(release(db, "P3"), "held")
        reconcile(db, EXPORT)
        self.assertEqual(approve(db, "P3", "Picker", 1), "denied")
        self.assertEqual(approve(db, "P3", OWNER, 9), "invalid")
        self.assertEqual(release(db, "P3"), "held")
        self.assertEqual(approve(db, "P3", OWNER, 1), "approved")
        self.assertEqual(approve(db, "P3", OWNER, 1), "already approved")
        self.assertEqual(release(db, "P3"), "released")
        self.assertEqual(release(db, "P3"), "already released")
        self.assertEqual(release(db, "P2"), "released")
        self.assertEqual(dict(db.execute("SELECT * FROM releases")), {"P3": 1, "P2": 4})
        self.assertEqual(snapshot(db, EXPORT)["exceptions"], {})
