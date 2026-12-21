"""Restart and deadline checks for the synthetic order watch."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from lab import OrderStore
from overdue import DurableWatch


class AlertTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "orders.db"

    def test_commit_timestamp_rolls_back_and_does_not_move_on_retry(self):
        with closing(OrderStore(self.path)) as orders:
            with self.assertRaises(RuntimeError):
                orders.create("A", 1, committed_minute=0, fail_before_commit=True)
            self.assertEqual(orders.db.execute("SELECT count(*) FROM order_times").fetchone()[0], 0)
            self.assertTrue(orders.create("A", 1, committed_minute=1))
            self.assertFalse(orders.create("A", 1, committed_minute=4))
            watch = DurableWatch(orders, "commit", 5)
            self.assertEqual(watch.scan(5), [])
            self.assertEqual(watch.scan(6)[0]["order"], "A")

    def test_reopen_before_and_after_deadline(self):
        for clock in ("seen", "commit"):
            path = self.path.with_name(clock + ".db")
            with closing(OrderStore(path)) as orders:
                orders.create("A", 1, committed_minute=0)
                self.assertEqual(DurableWatch(orders, clock, 5).scan(0), [])
            with closing(OrderStore(path)) as orders:
                watch = DurableWatch(orders, clock, 5)
                self.assertEqual(watch.scan(4), [])
                self.assertEqual(watch.scan(5), [dict(order="A", minute=5, state="open",
                                                       owner="Order operations")])
            with closing(OrderStore(path)) as orders:
                watch = DurableWatch(orders, clock, 5)
                self.assertEqual(watch.scan(5), [])
                orders.acknowledge("A")
                self.assertEqual(watch.scan(7)[0]["state"], "cleared")
                self.assertEqual(watch.scan(7), [])
                self.assertEqual(watch.history(), [dict(order="A", first_seen=0, start=0,
                                                         due=5, opened=5, cleared=7)])

    def test_two_connections_cannot_both_open(self):
        with closing(OrderStore(self.path)) as orders:
            orders.create("A", 1, committed_minute=0)
            DurableWatch(orders, "commit", 5).scan(0)
        barrier = Barrier(2, timeout=5)
        def scan(_):
            with closing(OrderStore(self.path)) as orders:
                watch = DurableWatch(orders, "commit", 5)
                barrier.wait()
                return watch.scan(5)
        with ThreadPoolExecutor(max_workers=2) as pool:
            events = list(pool.map(scan, range(2)))
        self.assertEqual(sorted(map(len, events)), [0, 1])

    def test_missing_timestamp_cannot_be_invented(self):
        with closing(OrderStore(self.path)) as orders:
            orders.create("A", 1, committed_minute=0)
            orders.create("B", 1)
            watch = DurableWatch(orders, "commit", 5)
            with self.assertRaisesRegex(ValueError, "commit minute"):
                watch.scan(7)
            self.assertEqual(watch.history(), [])
            orders.acknowledge("B")
            self.assertEqual(watch.scan(5)[0]["order"], "A")

    def test_disappearing_intent_is_not_an_acknowledgement(self):
        with closing(OrderStore(self.path)) as orders:
            orders.create("A", 1, committed_minute=0)
            watch = DurableWatch(orders, "commit", 5)
            self.assertEqual(watch.scan(5)[0]["state"], "open")
            with orders.db:
                orders.db.execute("DELETE FROM outbox WHERE id='A'")
            self.assertEqual(watch.scan(6), [])
            self.assertIsNone(watch.history()[0]["cleared"])

    def test_first_scan_after_ack_does_not_create_a_retroactive_incident(self):
        with closing(OrderStore(self.path)) as orders:
            orders.create("A", 1, committed_minute=0)
            orders.acknowledge("A")
            watch = DurableWatch(orders, "commit", 5)
            self.assertEqual(watch.scan(8), [])
            self.assertEqual(watch.history(), [])

    def test_independent_orders_and_clock_guards(self):
        with closing(OrderStore(self.path)) as orders:
            for bad in (-1, True, 2.5):
                with self.assertRaises(ValueError):
                    orders.create("invalid", 1, committed_minute=bad)
            watch = DurableWatch(orders, "commit", 5)
            orders.create("A", 1, committed_minute=0)
            orders.create("B", 1, committed_minute=4)
            with self.assertRaises(ValueError):
                watch.scan(3)
            self.assertEqual([e["order"] for e in watch.scan(5)], ["A"])
            self.assertEqual([e["order"] for e in watch.scan(9)], ["B"])
        with closing(OrderStore(self.path)) as orders:
            for clock, threshold, minute in (("commit", 5, 8), ("seen", 5, 10), ("commit", 1, 10)):
                with self.assertRaises(ValueError):
                    DurableWatch(orders, clock, threshold).scan(minute)

    def test_restarted_processes_different_scan_times_and_recovery(self):
        report = json.loads(subprocess.check_output([sys.executable, "-B", str(Path(__file__).with_name("alerts.py"))]))
        for scenario, openings in {"restart": [None, 5, 5], "long": [9, 5, 5],
                                   "late": [9, 8, 5], "offline": [11, 11, 6]}.items():
            row = report["scenarios"][scenario]
            for clock, expected in zip(("memory", "seen", "commit"), openings):
                run = row["runs"][clock]
                changes = [(e["minute"], e["state"]) for e in run["changes"]]
                self.assertEqual(changes, [] if expected is None else
                                 [(expected, "open"), (row["recovery"], "cleared")])
                self.assertEqual(run["repeat_changes"], [])
                self.assertEqual(run["timeline"][-1]["pending"], 0)
                self.assertEqual(run["timeline"][-1]["confirmations"], 2)
                self.assertEqual(run["timeline"][-1]["active"], 0)
                six = next(s for s in run["timeline"] if s["minute"] == 6)
                self.assertEqual((six["pending"], six["confirmations"]), (1, 2))
                if clock != "memory":
                    self.assertEqual(run["history"][0]["opened"], expected)
                    self.assertEqual(run["history"][0]["cleared"], row["recovery"])
        self.assertEqual(report["scenarios"]["offline"]["runs"]["commit"]["history"][0]["due"], 5)
