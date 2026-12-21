import unittest

from lab import simulate


class RetryPolicyTests(unittest.TestCase):
    def test_fixed_outage(self):
        report = simulate()
        self.assertEqual(report, simulate())
        self.assertEqual(report["qualifying"], ["breaker"])
        runs = report["runs"]
        self.assertEqual({k: (r["requests"], r["all_saved_s"]) for k, r in runs.items()},
                         {"once": (4, None), "immediate": (19, 5),
                          "budget": (10, None), "breaker": (7, 6)})
        self.assertEqual([e["second"] for e in runs["budget"]["events"] if e["order"] == "B"],
                         [0, 1, 3])
        self.assertEqual([(e["second"], e["order"], e["result"]) for e in runs["breaker"]["events"]
                          if e["probe"]], [(3, "A", "unavailable"), (6, "A", "saved")])

    def test_window_changes_the_decision(self):
        short = simulate(1, 2)
        self.assertEqual(short["qualifying"], ["immediate", "budget"])
        self.assertEqual(short["runs"]["breaker"]["pending"], ["A", "B", "C"])
        self.assertEqual(simulate(9, 8)["qualifying"], [])
        self.assertEqual(simulate(3, 3)["runs"]["budget"]["all_saved_s"], 3)
        self.assertEqual(simulate(0, 0)["runs"]["once"]["all_saved_s"], 0)

    def test_no_disappearing_or_repeated_orders(self):
        for outage in range(12):
            for deadline in range(12):
                for key, row in simulate(outage, deadline)["runs"].items():
                    with self.subTest(policy=key, outage=outage, deadline=deadline):
                        events = row["events"]
                        self.assertEqual(row["requests"], len(events))
                        self.assertEqual([e["result"] for e in events if e["order"] == "D"], ["invalid"])
                        self.assertTrue(all(e["second"] <= deadline for e in events))
                        saves = [e for e in events if e["result"] == "saved"]
                        self.assertTrue(all(e["second"] >= outage for e in saves))
                        self.assertCountEqual([e["order"] for e in saves], row["completed"])
                        self.assertCountEqual(row["completed"] + row["pending"], ["A", "B", "C"])
                        self.assertEqual(row["first_save_s"], min((e["second"] for e in saves), default=None))
                        self.assertEqual(row["rejected"], ["D"])

    def test_invalid_timing(self):
        for invalid in (-1, 61, True, 0.5):
            with self.assertRaises(ValueError):
                simulate(invalid)
            with self.assertRaises(ValueError):
                simulate(deadline=invalid)
