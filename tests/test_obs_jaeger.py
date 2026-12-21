import base64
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
import obs_jaeger


def available():
    try:
        return bool(Path(os.environ.get('WORKBENCH_OTELCOL', '/missing')).is_file()
                    and Path(os.environ.get('WORKBENCH_JAEGER', '/missing')).is_file()
                    and importlib.util.find_spec('opentelemetry.sdk.trace')
                    and importlib.util.find_spec('opentelemetry.exporter.otlp.proto.http.trace_exporter'))
    except ModuleNotFoundError:
        return False


class JaegerUnitTests(unittest.TestCase):
    def test_id_formats_and_invalid_length(self):
        data = bytes.fromhex('0123456789abcdef')
        self.assertEqual(obs_jaeger.decode_id(data.hex().upper(), 8), data.hex())
        self.assertEqual(obs_jaeger.decode_id(base64.b64encode(data).decode(), 8), data.hex())
        with self.assertRaises(ValueError):
            obs_jaeger.decode_id(base64.b64encode(b'bad').decode(), 8)

    def test_missing_sdk_reports_dependency(self):
        with patch.object(importlib.util, 'find_spec', return_value=None):
            with self.assertRaisesRegex(ValueError, 'OpenTelemetry SDK'):
                obs_jaeger.run_demo('/missing', '/missing')

    def test_verifier_reports_missing_mcp_dependency(self):
        with patch.object(importlib.util, 'find_spec', side_effect=lambda name: None if name == 'mcp' else True):
            with self.assertRaisesRegex(ValueError, 'MCP SDK'):
                obs_jaeger.run_demo('/missing', '/missing', verify=True)


@unittest.skipUnless(available(), 'optional SDK, WORKBENCH_OTELCOL and WORKBENCH_JAEGER required')
class JaegerTransportTest(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('mcp'), 'optional MCP SDK required')
    def test_verify_local_store_and_backend_for_same_synthetic_call(self):
        env = dict(os.environ, OTEL_EXPORTER_OTLP_HEADERS='x-private=PRIVATE_SECRET',
                   OTEL_EXPORTER_OTLP_ENDPOINT='https://invalid.example',
                   HTTP_PROXY='http://invalid.example')
        process = subprocess.run([sys.executable, str(ROOT / 'tools/workbench.py'), 'obs', 'verify-export',
                                  env['WORKBENCH_OTELCOL'], '--jaeger', env['WORKBENCH_JAEGER']],
                                 cwd=ROOT, env=env, capture_output=True, text=True, timeout=50)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertNotIn('PRIVATE_SECRET', process.stdout + process.stderr)
        result = json.loads(process.stdout)
        self.assertTrue(result['synthetic'])
        self.assertEqual(result['accepted']['tool_result'], 'ok')
        self.assertEqual(result['accepted']['local_events'], 1)
        self.assertEqual(result['accepted']['privacy'], 'valid')
        self.assertEqual(result['accepted']['sdk_export'], 'acknowledged')
        self.assertEqual(result['accepted']['backend_spans'], 1)
        self.assertTrue(result['accepted']['correlation_verified'])
        self.assertEqual(result['blocked']['tool_result'], 'ok')
        self.assertEqual(result['blocked']['privacy'], 'invalid')
        self.assertEqual(result['blocked']['sdk_export'], 'blocked')
        self.assertEqual(result['blocked']['exporter_calls'], 0)
        self.assertEqual(result['blocked']['backend_spans'], 0)
        self.assertEqual(result['self_trace_connections'], 0)
        self.assertNotIn('trace_id', process.stdout)
        self.assertNotIn('span_id', process.stdout)

    def test_queued_trace_reaches_recovered_backend(self):
        env = dict(os.environ, OTEL_EXPORTER_OTLP_HEADERS='x-private=PRIVATE_SECRET',
                   OTEL_RESOURCE_ATTRIBUTES='private=PRIVATE_SECRET', HTTP_PROXY='http://invalid.example')
        process = subprocess.run([sys.executable, str(ROOT / 'tools/workbench.py'), 'obs', 'jaeger-recovery',
                                  env['WORKBENCH_OTELCOL'], '--jaeger', env['WORKBENCH_JAEGER']],
                                 cwd=ROOT, env=env, capture_output=True, text=True, timeout=50)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertNotIn('PRIVATE_SECRET', process.stdout + process.stderr)
        report = json.loads(process.stdout)
        self.assertEqual(report['backend_before'], 'unavailable')
        self.assertEqual(report['sdk_acknowledged'], 4)
        self.assertGreaterEqual(report['downstream_rejections'], 1)
        self.assertEqual((report['forwarded_spans'], report['queried_spans']), (4, 4))
        self.assertEqual(report['duplicates_observed'], 0)
        self.assertTrue(report['matching_ids_and_links'])
        self.assertTrue(report['backend_verified'])
        self.assertTrue(report['diagnosis_unchanged'])
        self.assertEqual(report['self_trace_connections'], 0)
        self.assertNotIn('trace_id', process.stdout)
        self.assertNotIn('span_id', process.stdout)

    def test_collector_to_backend_and_stopped_backend(self):
        env = dict(os.environ, OTEL_EXPORTER_OTLP_HEADERS='x-private=PRIVATE_SECRET',
                   OTEL_EXPORTER_OTLP_ENDPOINT='https://invalid.example',
                   OTEL_RESOURCE_ATTRIBUTES='private=PRIVATE_SECRET', HTTP_PROXY='http://invalid.example',
                   OTEL_TRACES_SAMPLER='always_on')
        process = subprocess.run([sys.executable, str(ROOT / 'tools/workbench.py'), 'obs', 'jaeger-demo',
                                  env['WORKBENCH_OTELCOL'], '--jaeger', env['WORKBENCH_JAEGER']],
                                 cwd=ROOT, env=env, capture_output=True, text=True, timeout=50)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertNotIn('PRIVATE_SECRET', process.stdout + process.stderr)
        report = json.loads(process.stdout)
        self.assertTrue(report['backend_verified'])
        self.assertEqual(report['query_api'], 'Jaeger v3 HTTP')
        self.assertEqual((report['sdk_spans'], report['queried_spans']), (4, 4))
        self.assertTrue(report['matching_ids_and_links'])
        self.assertEqual(report['span_attributes'], 0)
        self.assertEqual(report['resource'], {'service.name': 'workbench-synthetic'})
        self.assertEqual(report['self_trace_connections'], 0)
        self.assertEqual(report['backend_stopped'], {'query': 'unavailable', 'export_failure_observed': True,
                                                      'diagnosis_unchanged': True})
        self.assertNotIn('trace_id', process.stdout)
        self.assertNotIn('span_id', process.stdout)

    def test_memory_and_badger_restart_with_fresh_directory_control(self):
        env = dict(os.environ, OTEL_TRACES_SAMPLER='always_on',
                   OTEL_EXPORTER_OTLP_ENDPOINT='https://invalid.example')
        process = subprocess.run([sys.executable, str(ROOT / 'tools/workbench.py'), 'obs', 'jaeger-restart',
                                  env['WORKBENCH_OTELCOL'], '--jaeger', env['WORKBENCH_JAEGER']],
                                 cwd=ROOT, env=env, capture_output=True, text=True, timeout=65)
        self.assertEqual(process.returncode, 0, process.stderr)
        report = json.loads(process.stdout)
        self.assertTrue(report['synthetic'])
        self.assertEqual((report['memory']['before_restart'], report['memory']['after_restart']), (4, 0))
        self.assertEqual((report['badger']['before_restart'], report['badger']['after_restart']), (4, 4))
        self.assertEqual(report['badger']['fresh_directory'], 0)
        self.assertTrue(report['badger']['matching_ids_and_links'])
        for row in (report['memory'], report['badger']):
            self.assertTrue(row['clean_shutdown'])
            self.assertEqual(row['self_trace_connections'], 0)
        self.assertNotIn('trace_id', process.stdout)
        self.assertNotIn('span_id', process.stdout)
