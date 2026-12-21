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
import obs_otel


def sdk_available():
    try:
        return bool(importlib.util.find_spec('opentelemetry.sdk.trace') and
                    importlib.util.find_spec('opentelemetry.exporter.otlp.proto.http.trace_exporter'))
    except ModuleNotFoundError:
        return False


class DependencyTest(unittest.TestCase):
    def test_missing_sdk_gives_install_hint(self):
        with patch.object(importlib.util, 'find_spec', return_value=None):
            with self.assertRaisesRegex(ValueError, 'opentelemetry-sdk'):
                obs_otel.run_demo()


@unittest.skipUnless(sdk_available(), 'optional OpenTelemetry SDK not installed')
class TransportTest(unittest.TestCase):
    def test_loopback_and_rejection_with_hostile_environment(self):
        env = dict(os.environ, OTEL_EXPORTER_OTLP_HEADERS='x-private=PRIVATE_SECRET',
                   OTEL_EXPORTER_OTLP_ENDPOINT='https://invalid.example',
                   OTEL_RESOURCE_ATTRIBUTES='private=PRIVATE_SECRET', HTTP_PROXY='http://invalid.example')
        result = subprocess.run([sys.executable, str(ROOT / 'tools/workbench.py'), 'obs', 'otel-demo'],
                                cwd=ROOT, env=env, capture_output=True, text=True, timeout=35)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('PRIVATE_SECRET', result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['accepted']['accepted_spans'], 4)
        self.assertEqual(report['accepted']['tree']['children'], ['validate', 'select_rule', 'diagnose'])
        self.assertEqual(report['accepted']['span_attributes'], 0)
        self.assertEqual(report['accepted']['span_events'], 0)
        self.assertEqual(report['rejected']['accepted_spans'], 0)
        self.assertEqual(report['rejected']['requests'], 4)
        self.assertEqual(report['accepted']['diagnosis'], report['rejected']['diagnosis'])
