from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from lab import CONTRACT, HERE, check, estimate, recording, run
from store import connect, execute


class SessionTests(unittest.TestCase):
    def test_process_restart_matches_local_worker_recording(self):
        rows = run("sqlite")["rows"]
        self.assertEqual(rows, recording()["rows"])
        self.assertEqual([r["result"] for r in rows],
                         ["saved", "read", "repeat", "stale", "saved", "repeat", "conflict", "read", "read"])
        self.assertEqual([len(r["history"]) for r in rows], [1, 1, 1, 1, 2, 2, 2, 0, 0])
        self.assertEqual([r["plan"] for r in rows[5]["history"]], ["relay", "compare"])

    def test_incomplete_or_inconsistent_evidence_is_rejected(self):
        rows = recording()["rows"]
        for invalid in (rows[:-1], rows + [rows[0]]):
            with self.assertRaises(ValueError):
                check(invalid)
        changed = deepcopy(rows)
        changed[3]["history"][0]["plan"] = "compare"
        with self.assertRaises(ValueError):
            check(changed)

    def test_two_writers_share_one_base(self):
        first = CONTRACT["before"][0]
        for other, expected in [(first, "repeat"), (CONTRACT["after"][2], "stale")]:
            with TemporaryDirectory() as tmp:
                path = Path(tmp) / "shared.db"
                connect(path).close()
                barrier = Barrier(2, timeout=5)

                def submit(command):
                    with closing(connect(path)) as db:
                        barrier.wait()
                        return execute(db, command)

                with ThreadPoolExecutor(max_workers=2) as pool:
                    left, right = pool.map(submit, (first, other))
                self.assertEqual({left["result"], right["result"]}, {"saved", expected})
                self.assertEqual(left["history"], right["history"])
                self.assertEqual(len(left["history"]), 1)

    def test_reuse_with_changed_base_is_a_conflict_and_rooms_are_independent(self):
        with closing(connect(":memory:")) as db:
            save = CONTRACT["before"][0]
            execute(db, save)
            self.assertEqual(execute(db, dict(save, base=1))["result"], "conflict")
            self.assertEqual(execute(db, dict(save, room="other"))["result"], "saved")
            for change in (dict(room="other-room"), dict(base=-1), dict(base=True),
                           dict(plan="unknown"), dict(prompt="private")):
                with self.assertRaises(ValueError):
                    execute(db, dict(save, **change))
            self.assertEqual(len(execute(db, {"room": "orders"})["history"]), 1)


class Estimates(unittest.TestCase):
    def setUp(self):
        self.options = json.loads((HERE / "options.json").read_text())

    def test_effort_fees_and_constraints(self):
        model = estimate(self.options)
        self.assertEqual([row["euros"] for row in model["totals"].values()], [2050, 2960, 2120])
        self.assertEqual(model["lowest_eligible"], ["managed"])
        self.assertEqual(estimate(self.options, shared=False)["lowest_eligible"], ["local"])
        self.assertEqual(estimate(self.options, external=False)["lowest_eligible"], ["container"])
        self.assertEqual(estimate(self.options, rate=10)["lowest_eligible"], ["container"])
        self.assertEqual(estimate(self.options, rate=15)["lowest_eligible"], ["container", "managed"])
        self.assertEqual(estimate(self.options, sessions=60, shared=False)["lowest_eligible"], ["managed"])

    def test_inputs_and_fixed_costs(self):
        self.assertEqual(estimate(self.options, sessions=0)["totals"]["local"]["minutes"], 60)
        self.assertEqual(estimate(self.options, rate=0)["totals"]["managed"]["euros"], 720)
        for args in (dict(rate=301), dict(sessions=501), dict(sessions=-1), dict(rate=1.2), dict(rate=True)):
            with self.assertRaises(ValueError):
                estimate(self.options, **args)
