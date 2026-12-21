"""Local cross-process trace of a synthetic, idempotent business effect."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_integration_trace


def sdk_available():
    try:
        return bool(importlib.util.find_spec('opentelemetry.sdk.trace') and
                    importlib.util.find_spec('opentelemetry.exporter.otlp.proto.http.trace_exporter'))
    except ModuleNotFoundError:
        return False


class DependencyTest(unittest.TestCase):
    def test_missing_sdk_is_actionable(self):
        with patch.object(importlib.util, 'find_spec', return_value=None):
            with self.assertRaisesRegex(ValueError, 'opentelemetry-sdk'):
                obs_integration_trace.run_demo()

    def test_exporter_rejects_non_loopback_destinations(self):
        for endpoint in ('https://example.com/v1/traces', 'http://localhost:4318/v1/traces',
                         'http://127.0.0.1:4318/v1/traces?token=secret'):
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                obs_integration_trace.provider(endpoint, 'workbench-order')


@unittest.skipUnless(sdk_available(), 'optional OpenTelemetry SDK not installed')
class IntegrationTraceTest(unittest.TestCase):
    def test_cross_process_trace_and_independent_ledger(self):
        env = dict(os.environ, OTEL_EXPORTER_OTLP_HEADERS='x-secret=PRIVATE_SECRET',
                   OTEL_RESOURCE_ATTRIBUTES='private=PRIVATE_SECRET', HTTP_PROXY='http://invalid.example')
        result = subprocess.run([sys.executable, '-B', 'tools/workbench.py', 'obs', 'integration-trace-demo'],
                                cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('PRIVATE_SECRET', result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report['synthetic'])
        self.assertEqual(report['trace']['spans'], 9)
        self.assertTrue(report['trace']['cross_process_parents_verified'])
        self.assertEqual(report['trace']['span_attributes'], 0)
        self.assertEqual(report['after_first']['confirmations'], 1)
        self.assertEqual(report['diagnosis']['action'], 'check_ledger')
        self.assertFalse(report['retry']['created_confirmation'])
        self.assertEqual((report['final']['orders'], report['final']['confirmations'], report['final']['pending']), (1, 1, 0))
        failure = report['telemetry_failure_drill']
        self.assertEqual(failure['receiver'], 'rejected')
        self.assertEqual(failure['export_requests'], 9)
        self.assertEqual(failure['accepted_spans'], 0)
        self.assertIsNone(failure['cross_process_parents_verified'])
        self.assertTrue(failure['business_state_unchanged'])
        self.assertTrue(failure['diagnosis_unchanged'])

    def test_invalid_context_is_detected(self):
        with self.assertRaisesRegex(ValueError, 'experiment failed'):
            obs_integration_trace.run_demo(break_context=True)


if __name__ == '__main__':
    unittest.main()
