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
import obs_collector


def available():
    binary = os.environ.get('WORKBENCH_OTELCOL', '')
    try:
        return bool(binary and Path(binary).is_file() and
                    importlib.util.find_spec('opentelemetry.sdk.trace') and
                    importlib.util.find_spec('opentelemetry.exporter.otlp.proto.http.trace_exporter'))
    except ModuleNotFoundError:
        return False


class DependencyTests(unittest.TestCase):
    def test_missing_sdk(self):
        with patch.object(importlib.util, 'find_spec', return_value=None):
            with self.assertRaisesRegex(ValueError, 'OpenTelemetry SDK'):
                obs_collector.run_demo('/no/such/binary')


@unittest.skipUnless(available(), 'optional SDK and WORKBENCH_OTELCOL binary required')
class CollectorTest(unittest.TestCase):
    def test_forwarded_and_stopped_with_hostile_environment(self):
        env = dict(os.environ, OTEL_EXPORTER_OTLP_HEADERS='x-private=PRIVATE_SECRET',
                   OTEL_EXPORTER_OTLP_ENDPOINT='https://invalid.example',
                   OTEL_RESOURCE_ATTRIBUTES='private=PRIVATE_SECRET', HTTP_PROXY='http://invalid.example')
        result = subprocess.run([sys.executable, str(ROOT / 'tools/workbench.py'), 'obs',
                                 'collector-demo', env['WORKBENCH_OTELCOL']],
                                cwd=ROOT, env=env, capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('PRIVATE_SECRET', result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['forwarded_spans'], 4)
        self.assertEqual(report['tree']['children'], ['validate', 'select_rule', 'diagnose'])
        self.assertEqual(report['span_attributes'], 0)
        self.assertEqual(report['span_events'], 0)
        self.assertEqual(report['after_collector_stop']['additional_spans'], 0)
        self.assertEqual(report['after_collector_stop']['diagnosis'], report['diagnosis'])

    def test_rejects_missing_executable(self):
        with self.assertRaisesRegex(ValueError, 'missing or not executable'):
            obs_collector.run_demo('/no/such/binary')

    def test_recovery_after_temporary_receiver_failure(self):
        env = dict(os.environ, OTEL_EXPORTER_OTLP_HEADERS='x-private=PRIVATE_SECRET',
                   OTEL_EXPORTER_OTLP_ENDPOINT='https://invalid.example')
        proc = subprocess.run([sys.executable, str(ROOT / 'tools/workbench.py'), 'obs',
                               'collector-recovery', env['WORKBENCH_OTELCOL']], cwd=ROOT,
                              env=env, capture_output=True, text=True, timeout=45)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn('PRIVATE_SECRET', proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        off, queued = report['retry_disabled'], report['memory_queue']
        self.assertGreaterEqual(off['rejected_requests'], 1)
        self.assertGreaterEqual(queued['rejected_requests'], 1)
        self.assertEqual((off['before_recovery'], off['after_recovery']), (0, 0))
        self.assertEqual((queued['before_recovery'], queued['after_recovery'], queued['distinct_spans']), (0, 4, 4))
        self.assertEqual(off['diagnosis'], queued['diagnosis'])
