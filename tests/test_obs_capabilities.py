"""The offline comparison stays scoped, structured and available in the CLI."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_capabilities


class CapabilityInventoryTest(unittest.TestCase):
    def test_comparison_has_required_sources_and_no_fabricated_local_verification(self):
        report = obs_capabilities.report()
        names = {item['name'] for item in report['technologies']}
        self.assertEqual(names, {'OpenTelemetry', 'Langfuse', 'OpenLLMetry', 'OpenInference',
                                 'Arize Phoenix', 'MLflow Tracing', 'LiteLLM', 'LangSmith',
                                 'Weave', 'Helicone', 'Grafana', 'Prometheus', 'Jaeger',
                                 'Grafana Tempo', 'Grafana Loki'})
        self.assertEqual(len(names), len(report['technologies']))
        for item in report['technologies']:
            self.assertTrue(item['source'].startswith('https://'))
            self.assertTrue(all(item[field] for field in ('role', 'signals', 'integration', 'languages', 'deployment',
                                                         'license', 'privacy', 'local_evidence')))
            if item['name'] not in {'OpenTelemetry', 'Jaeger'}:
                self.assertIn('not locally tested', item['local_evidence'])

    def test_infrastructure_signals_are_not_interchangeable(self):
        items = {item['name']: item for item in obs_capabilities.report()['technologies']}
        self.assertIn('metrics', items['Prometheus']['signals'].lower())
        self.assertIn('trace', items['Jaeger']['signals'].lower())
        self.assertIn('trace', items['Grafana Tempo']['signals'].lower())
        self.assertIn('log', items['Grafana Loki']['signals'].lower())
        self.assertIn('source', items['Grafana']['integration'].lower())

    def test_cli_matches_offline_data_and_makes_no_network_request(self):
        with patch('socket.socket', side_effect=AssertionError('Unexpected network access')):
            report = obs_capabilities.report()
        result = subprocess.run([sys.executable, '-B', 'tools/workbench.py', 'obs', 'capabilities'],
                                cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        self.assertEqual(json.loads(result.stdout), report)

    def test_cli_rejects_unrelated_arguments(self):
        result = subprocess.run([sys.executable, '-B', 'tools/workbench.py', 'obs', 'capabilities', 'unexpected'],
                                cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')


if __name__ == '__main__':
    unittest.main()
