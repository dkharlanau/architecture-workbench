"""Self-assessment claims remain synthetic, bounded and distinct from evidence."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_maturity
import workbench


class MaturityTest(unittest.TestCase):
    def test_fixture_reports_claims_and_unknowns_without_scoring(self):
        fixture = ROOT / 'labs/ai-observability/maturity-fixture.json'
        report = obs_maturity.assess(json.loads(fixture.read_text()))
        self.assertTrue(report['synthetic'])
        self.assertEqual(report['summary'], {'reported_met': 2, 'reported_gap': 2, 'unknown': 5})
        self.assertNotIn('score', report)
        self.assertTrue(all(row['required_evidence'] and row['next_check'] for row in report['checks']))
        self.assertEqual(report['verification'], 'not independently verified')

    def test_empty_input_keeps_all_checks_unknown(self):
        report = obs_maturity.assess({'synthetic': True, 'schema_version': 1, 'responses': {}})
        self.assertEqual(report['summary'], {'reported_met': 0, 'reported_gap': 0, 'unknown': 9})

    def test_rejects_untrusted_extra_fields_and_bad_states(self):
        base = {'synthetic': True, 'schema_version': 1, 'responses': {}}
        for bad in (dict(base, synthetic=False), dict(base, prompt='PRIVATE_SECRET'),
                    dict(base, responses={'privacy': 'PRIVATE_SECRET'}),
                    dict(base, responses={'unknown_check': 'met'}), dict(base, schema_version=True)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                obs_maturity.assess(bad)

    def test_cli_output_and_invalid_input_do_not_expose_contents(self):
        def cli(path):
            out, err = io.StringIO(), io.StringIO()
            with patch.object(sys, 'argv', ['workbench.py', 'obs', 'maturity', str(path)]), \
                    redirect_stdout(out), redirect_stderr(err):
                code = workbench.main()
            return code, out.getvalue(), err.getvalue()
        fixture = ROOT / 'labs/ai-observability/maturity-fixture.json'
        code, out, err = cli(fixture)
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(json.loads(out), obs_maturity.assess(json.loads(fixture.read_text())))
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'invalid.json'
            for data in ('PRIVATE_SECRET', 'PRIVATE_SECRET' * 5000,
                         '{"synthetic":true,"schema_version":1,"responses":{"privacy":"met","privacy":"gap"}}'):
                path.write_text(data)
                code, out, err = cli(path)
                self.assertEqual((code, out), (1, ''))
                self.assertNotIn('PRIVATE_SECRET', err)

    def test_cli_in_separate_process(self):
        process = subprocess.run([sys.executable, '-B', 'tools/workbench.py', 'obs', 'maturity',
                                  'labs/ai-observability/maturity-fixture.json'],
                                 cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual((process.returncode, process.stderr), (0, ''))
        self.assertEqual(json.loads(process.stdout)['verification'], 'not independently verified')


if __name__ == '__main__':
    unittest.main()
