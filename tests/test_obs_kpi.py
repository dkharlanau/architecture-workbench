"""Synthetic outcome rates must not turn unknown cases into failures or successes."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_kpi


class OutcomeRateTest(unittest.TestCase):
    def test_unknown_outcomes_create_a_range_not_a_complete_rate(self):
        report = obs_kpi.outcome_rate(7, 1, 2)
        self.assertEqual(report['expected'], 10)
        self.assertEqual(report['confirmed_success'], 7)
        self.assertEqual(report['confirmed_failure'], 1)
        self.assertEqual(report['unknown'], 2)
        self.assertEqual(report['confirmed_success_fraction'], 0.7)
        self.assertEqual(report['possible_success_fraction'], 0.9)
        self.assertIsNone(report['success_rate'])

    def test_complete_and_empty_denominators(self):
        complete = obs_kpi.outcome_rate(7, 3, 0)
        self.assertEqual(complete['success_rate'], 0.7)
        self.assertEqual(complete['possible_success_fraction'], 0.7)
        empty = obs_kpi.outcome_rate(0, 0, 0)
        self.assertIsNone(empty['success_rate'])
        self.assertIsNone(empty['confirmed_success_fraction'])
        self.assertIsNone(empty['possible_success_fraction'])

    def test_bad_counts_are_rejected(self):
        for counts in ((-1, 0, 0), (True, 0, 0), (1, None, 0), (1.0, 0, 0), (1_000_001, 0, 0)):
            with self.subTest(counts=counts), self.assertRaises(ValueError):
                obs_kpi.outcome_rate(*counts)

    def test_every_possible_completion_is_within_bounds(self):
        for success in range(5):
            for failure in range(5):
                for unknown in range(5):
                    result = obs_kpi.outcome_rate(success, failure, unknown)
                    total = success + failure + unknown
                    if not total:
                        continue
                    for resolved_successes in range(unknown + 1):
                        actual = (success + resolved_successes) / total
                        self.assertLessEqual(result['confirmed_success_fraction'], actual)
                        self.assertLessEqual(actual, result['possible_success_fraction'])

    def test_cli_runs_documented_synthetic_exercise(self):
        result = subprocess.run([sys.executable, '-B', 'tools/workbench.py', 'obs', 'kpi-demo'],
                                cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        report = json.loads(result.stdout)
        self.assertTrue(report['synthetic'])
        self.assertEqual(report['outcomes'], obs_kpi.outcome_rate(7, 1, 2))
        self.assertIsNone(report['business_savings'])


if __name__ == '__main__':
    unittest.main()
