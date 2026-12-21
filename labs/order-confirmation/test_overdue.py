import unittest

from overdue import PendingWatch, simulate_watch


class OverdueTests(unittest.TestCase):
    def test_alert_at_five_minutes_and_clear_after_recovery(self):
        report = simulate_watch()
        self.assertEqual(report["changes"], [
            {"minute": 5, "order": "waiting", "state": "open", "owner": "Order operations"},
            {"minute": 7, "order": "waiting", "state": "cleared", "owner": "Order operations"},
        ])
        self.assertEqual(report["confirmations"], 2)
        self.assertEqual(report["orders"], 2)
        self.assertEqual(report["pending"], [])
        self.assertEqual(report["timeline"][-2], {
            "minute": 6, "pending": 1, "confirmations": 2, "alerts": 1,
        })

    def test_each_order_gets_its_own_clock(self):
        watch = PendingWatch(5)
        self.assertEqual(watch.observe(0, ["first"]), [])
        self.assertEqual(watch.observe(4, ["first", "second"]), [])
        self.assertEqual([e["order"] for e in watch.observe(5, ["first", "second"])], ["first"])
        self.assertEqual(watch.observe(6, ["first", "second"]), [])
        self.assertEqual([e["order"] for e in watch.observe(9, ["first", "second"])], ["second"])
        with self.assertRaises(ValueError):
            watch.observe(7, [])
