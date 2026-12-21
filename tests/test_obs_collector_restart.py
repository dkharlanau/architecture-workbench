import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


def available():
    binary = os.environ.get('WORKBENCH_OTELCOL_CONTRIB', '')
    try:
        return bool(binary and Path(binary).is_file() and
                    importlib.util.find_spec('opentelemetry.sdk.trace') and
                    importlib.util.find_spec('opentelemetry.exporter.otlp.proto.http.trace_exporter'))
    except ModuleNotFoundError:
        return False


@unittest.skipUnless(available(), 'optional SDK and WORKBENCH_OTELCOL_CONTRIB binary required')
class RestartTest(unittest.TestCase):
    def test_forced_restart_with_memory_and_file_storage(self):
        env = dict(os.environ, OTEL_EXPORTER_OTLP_HEADERS='x-private=PRIVATE_SECRET',
                   OTEL_EXPORTER_OTLP_ENDPOINT='https://invalid.example',
                   OTEL_RESOURCE_ATTRIBUTES='private=PRIVATE_SECRET')
        result = subprocess.run([sys.executable, str(ROOT / 'tools/workbench.py'), 'obs',
                                 'collector-restart', env['WORKBENCH_OTELCOL_CONTRIB']],
                                cwd=ROOT, env=env, capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('PRIVATE_SECRET', result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertIn('otelcol-contrib', report['collector_version'])
        for row in (report['memory'], report['file_storage']):
            self.assertEqual((row['producer_spans'], row['producer_acknowledged']), (4, 4))
        self.assertEqual((report['memory']['recovered'], report['memory']['missing']), (0, 4))
        self.assertEqual((report['file_storage']['recovered'], report['file_storage']['missing']), (4, 0))
        self.assertEqual(report['memory']['diagnosis'], report['file_storage']['diagnosis'])
