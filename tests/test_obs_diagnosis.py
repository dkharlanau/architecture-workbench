import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_diagnosis


class DiagnosisTests(unittest.TestCase):
    def test_demo_evaluates_computed_diagnoses(self):
        result = obs_diagnosis.demo()
        evaluation = result['evaluation']['workflows']
        self.assertEqual([r['verdict'] for r in evaluation['rules']['cases']], ['pass'] * 3)
        self.assertEqual([r['verdict'] for r in evaluation['baseline']['cases']], ['fail', 'fail', 'pass'])
        self.assertEqual([x['diagnosis']['cause'] for x in result['cases']],
                         ['missing_segment', 'invalid_quantity', 'route_unavailable'])
        self.assertTrue(all(x['steps'] == ['validate', 'select_rule', 'diagnose'] for x in result['cases']))

    def test_precedence_and_no_issue(self):
        self.assertEqual(obs_diagnosis.diagnose({'segments': [], 'quantity': 0, 'route': 'down'})['cause'],
                         'missing_segment')
        self.assertEqual(obs_diagnosis.diagnose({'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'down'})['cause'],
                         'invalid_quantity')
        self.assertIsNone(obs_diagnosis.diagnose({'segments': ['HEADER', 'ITEM'], 'quantity': 3, 'route': 'up'}))

    def test_changed_rule_fails_independent_expected_case(self):
        changed = {'cause': 'invalid_quantity', 'severity': 'low', 'action': 'retry_later'}
        with patch.dict(obs_diagnosis.RULES, {'invalid_quantity': changed}):
            case = obs_diagnosis.demo()['evaluation']['workflows']['rules']['cases'][1]
        self.assertEqual(case['verdict'], 'fail')
        self.assertEqual(case['checks']['action'], 'mismatch')

    def test_invalid_payload_fails_without_exposing_data(self):
        for payload in ({'segments': ['PRIVATE'], 'quantity': 1, 'route': 'up'},
                        {'segments': ['ITEM', 'ITEM'], 'quantity': 1, 'route': 'up'},
                        {'segments': [], 'quantity': True, 'route': 'up'},
                        {'segments': [], 'quantity': 1, 'route': 'PRIVATE'}):
            with self.assertRaises(ValueError) as error:
                obs_diagnosis.diagnose(payload)
            self.assertNotIn('PRIVATE', str(error.exception))

    def test_cli_matches_demo(self):
        output = subprocess.check_output([sys.executable, str(ROOT / 'tools/workbench.py'), 'obs',
                                          'diagnosis-demo'], text=True, cwd=ROOT)
        self.assertEqual(json.loads(output), obs_diagnosis.demo())
