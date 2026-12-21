"""Exercise each recorded step and separate technical and evaluation results."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_agent
import obs_diagnosis
import obs_diagnosis_trace
import obs_eval


class DiagnosisTraceTest(unittest.TestCase):
    def test_real_steps_and_reopened_span_hierarchy(self):
        with patch.object(obs_diagnosis, 'validate_message', wraps=obs_diagnosis.validate_message) as validate, \
             patch.object(obs_diagnosis, 'select_rule', wraps=obs_diagnosis.select_rule) as select, \
             patch.object(obs_eval, 'evaluate', wraps=obs_eval.evaluate) as evaluate:
            result = obs_diagnosis_trace.demo()
        self.assertEqual((validate.call_count, select.call_count, evaluate.call_count), (1, 1, 1))
        self.assertEqual(result['steps'], ['read_fixtures', 'validate', 'select_rule', 'mock_generation', 'evaluate'])
        self.assertEqual((result['stored_and_reopened'], result['evaluation_verdict']), (6, 'pass'))
        events = result['events']
        self.assertEqual([e['event_type'] for e in events], ['task', 'tool', 'tool', 'tool', 'model', 'tool'])
        self.assertTrue(all(e['parent_span_id'] == events[0]['span_id'] for e in events[1:]))
        self.assertEqual(events[0]['status'], 'ok')
        self.assertEqual(result['usage_provenance'], 'synthetic mock report')

    def test_valid_wrong_diagnosis_fails_quality_not_execution(self):
        class WrongProvider:
            def generate(self, _rule):
                return {'diagnosis': dict(obs_diagnosis.RULES['route_unavailable']), 'usage': None}
        result = obs_diagnosis_trace.workflow(WrongProvider())
        self.assertEqual(result['evaluation_verdict'], 'fail')
        self.assertEqual(result['events'][0]['status'], 'ok')
        self.assertIsNone(result['usage'])

    def test_invalid_response_and_writer_failure_do_not_leak_payloads(self):
        class BadProvider:
            def generate(self, _rule):
                return {'diagnosis': {'prompt': 'PRIVATE_SECRET'}, 'usage': None}
        stored = []
        with self.assertRaises(ValueError):
            obs_diagnosis_trace.workflow(BadProvider(), writer=stored.append)
        self.assertEqual(next(e for e in stored if e['event_type'] == 'model')['status'], 'error')
        self.assertEqual(next(e for e in stored if e['event_type'] == 'task')['status'], 'error')
        self.assertNotIn('PRIVATE_SECRET', str(stored))
        def broken(_):
            raise OSError('PRIVATE_SECRET')
        result = obs_diagnosis_trace.workflow(obs_agent.MockProvider(), writer=broken)
        self.assertEqual((result['evaluation_verdict'], result['recording_failures']), ('pass', 6))
        self.assertNotIn('PRIVATE_SECRET', str(result))

    def test_cli(self):
        process = subprocess.run([sys.executable, '-B', 'tools/workbench.py', 'obs', 'diagnosis-trace-demo'],
                                 cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual((process.returncode, process.stderr), (0, ''))
        self.assertEqual(json.loads(process.stdout)['evaluation_verdict'], 'pass')


if __name__ == '__main__':
    unittest.main()
