import json
from pathlib import Path
import subprocess
import sys
import unittest
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_eval


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.path = ROOT / 'labs/ai-observability/evaluation-fixture.json'
        self.fixture = json.loads(self.path.read_text())

    def test_comparison_and_separate_execution(self):
        report = obs_eval.evaluate(self.fixture)
        a, b = report['workflows']['A'], report['workflows']['B']
        self.assertEqual([x['verdict'] for x in a['cases']], ['pass', 'fail', 'unknown'])
        self.assertEqual([x['verdict'] for x in b['cases']], ['pass', 'pass', 'pass'])
        self.assertEqual(a['execution'], {'completed': 2, 'error': 1, 'unknown': 0})
        self.assertEqual((a['matched'], a['mismatched'], a['missing']), (4, 2, 3))
        self.assertEqual((b['matched'], b['mismatched'], b['missing']), (9, 0, 0))
        self.assertIsNone(a['score'])
        self.assertEqual(b['score'], '1')

    def test_missing_is_unknown_and_wrong_plus_missing_fails(self):
        fixture = deepcopy(self.fixture)
        fixture['workflows']['B'][0]['diagnosis']['action'] = None
        result = obs_eval.evaluate(fixture)['workflows']['B']['cases'][0]
        self.assertEqual(result['verdict'], 'unknown')
        fixture['workflows']['B'][0]['diagnosis']['severity'] = 'low'
        result = obs_eval.evaluate(fixture)['workflows']['B']['cases'][0]
        self.assertEqual(result['verdict'], 'fail')
        self.assertEqual(result['checks']['action'], 'unknown')

    def test_bad_case_and_diagnosis_rejected(self):
        for change in ('extra', 'duplicate', 'badvalue', 'nonsynthetic'):
            fixture = deepcopy(self.fixture)
            if change == 'extra':
                fixture['workflows']['A'][0]['diagnosis']['prompt'] = 'PRIVATE'
            elif change == 'duplicate':
                fixture['cases'].append(fixture['cases'][0])
            elif change == 'badvalue':
                fixture['workflows']['A'][0]['diagnosis']['action'] = 'PRIVATE'
            else:
                fixture['synthetic'] = False
            with self.assertRaises(ValueError):
                obs_eval.evaluate(fixture)

    def test_absent_result_is_unknown_and_duplicates_fail(self):
        fixture = deepcopy(self.fixture)
        fixture['workflows']['B'].pop()
        row = obs_eval.evaluate(fixture)['workflows']['B']['cases'][-1]
        self.assertEqual((row['execution'], row['verdict']), ('unknown', 'unknown'))
        fixture['workflows']['B'].append(fixture['workflows']['B'][0])
        with self.assertRaises(ValueError):
            obs_eval.evaluate(fixture)

    def test_execution_is_not_an_answer_quality_claim(self):
        fixture = deepcopy(self.fixture)
        fixture['workflows']['B'][0]['execution'] = 'error'
        row = obs_eval.evaluate(fixture)['workflows']['B']['cases'][0]
        self.assertEqual((row['execution'], row['verdict']), ('error', 'pass'))

    def test_cli_matches_library(self):
        output = subprocess.check_output([sys.executable, str(ROOT / 'tools/workbench.py'), 'obs',
                                          'evaluate', str(self.path)], text=True, cwd=ROOT)
        self.assertEqual(json.loads(output), obs_eval.evaluate(self.fixture))
