"""Exercise actual offline functions and the deterministic mock provider."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_agent
import obs_diagnosis


class OfflineAgentTest(unittest.TestCase):
    def setUp(self):
        self.message = {'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'up'}

    def test_actual_tools_and_mock_reported_usage(self):
        provider = obs_agent.MockProvider()
        with patch.object(obs_diagnosis, 'validate_message', wraps=obs_diagnosis.validate_message) as validate, \
             patch.object(obs_diagnosis, 'select_rule', wraps=obs_diagnosis.select_rule) as select:
            result = obs_agent.execute(self.message, provider)
        self.assertEqual((validate.call_count, select.call_count, provider.attempts), (1, 1, 1))
        self.assertEqual(result['diagnosis'], obs_diagnosis.RULES['invalid_quantity'])
        self.assertEqual(result['usage'], {'input_tokens': 120, 'output_tokens': 24})
        self.assertEqual(result['usage_provenance'], 'synthetic mock report')
        self.assertEqual(result['steps'], ['validate_message', 'select_rule', 'mock_generation'])
        self.assertEqual(result['total_usage'], result['usage'])
        self.assertEqual([event['event_type'] for event in result['events']], ['task', 'tool', 'tool', 'model'])
        self.assertTrue(all(event['parent_span_id'] == result['events'][0]['span_id'] for event in result['events'][1:]))

    def test_retry_timeout_marks_one_failed_attempt(self):
        provider = obs_agent.MockProvider(timeouts=1)
        result = obs_agent.execute(self.message, provider)
        model = [event for event in result['events'] if event['event_type'] == 'model']
        self.assertEqual([event['status'] for event in model], ['error', 'ok'])
        self.assertIsNone(model[0]['input_tokens'])
        self.assertEqual(provider.attempts, 2)
        self.assertIsNone(result['total_usage'])
        self.assertEqual(result['diagnosis'], obs_diagnosis.RULES['invalid_quantity'])

    def test_telemetry_write_failure_does_not_change_result(self):
        def broken(_event):
            raise sqlite3.OperationalError('PRIVATE_SECRET')
        result = obs_agent.execute(self.message, obs_agent.MockProvider(), writer=broken)
        self.assertEqual(result['diagnosis'], obs_diagnosis.RULES['invalid_quantity'])
        self.assertEqual(result['recording_failures'], 4)
        self.assertNotIn('PRIVATE_SECRET', str(result))
        rejected = obs_agent.execute(self.message, obs_agent.MockProvider(), writer=lambda _event: False)
        self.assertEqual(rejected['diagnosis'], result['diagnosis'])
        self.assertEqual(rejected['recording_failures'], 4)

    def test_exhausted_retry_and_invalid_response_mark_errors_without_payload(self):
        stored = []
        with self.assertRaises(TimeoutError):
            obs_agent.execute(self.message, obs_agent.MockProvider(timeouts=2), writer=stored.append)
        self.assertEqual([e['status'] for e in stored if e['event_type'] == 'model'], ['error', 'error'])
        self.assertEqual(next(e for e in stored if e['event_type'] == 'task')['status'], 'error')
        class BadProvider:
            def generate(self, _rule):
                return {'diagnosis': {'prompt': 'PRIVATE_SECRET'}, 'usage': None}
        stored.clear()
        with self.assertRaises(ValueError):
            obs_agent.execute(self.message, BadProvider(), writer=stored.append)
        self.assertNotIn('PRIVATE_SECRET', str(stored))
        self.assertEqual(next(e for e in stored if e['event_type'] == 'model')['status'], 'error')

    def test_missing_usage_remains_unknown(self):
        result = obs_agent.execute(self.message, obs_agent.MockProvider(usage=None))
        model = next(event for event in result['events'] if event['event_type'] == 'model')
        self.assertIsNone(model['input_tokens'])
        self.assertIsNone(model['output_tokens'])
        self.assertIsNone(result['usage'])
        self.assertIsNone(result['total_usage'])

    def test_offline_cli_is_executable(self):
        process = subprocess.run([sys.executable, '-B', 'tools/workbench.py', 'obs', 'demo'],
                                 cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual((process.returncode, process.stderr), (0, ''))
        output = json.loads(process.stdout)
        self.assertTrue(output['synthetic'])
        self.assertEqual(output['stored_and_reopened'], 4)
        self.assertEqual(output['workflow']['diagnosis']['action'], 'request_correction')
