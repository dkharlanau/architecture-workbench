"""Agent documentation is available without probing clients or the network."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_inspect


class AgentInspectorTest(unittest.TestCase):
    def test_all_agents_have_bounded_documented_evidence(self):
        with patch('socket.socket', side_effect=AssertionError('Unexpected network access')):
            report = obs_inspect.report()
        self.assertEqual({entry['id'] for entry in report['agents']},
                         {'codex', 'claude', 'copilot', 'opencode', 'gemini', 'codemie'})
        for entry in report['agents']:
            self.assertTrue(all(entry[field] for field in ('hooks', 'telemetry', 'mcp', 'privacy', 'workbench_evidence')))
            self.assertTrue(entry['sources'])
            self.assertTrue(all(source.startswith('https://') for source in entry['sources']))

    def test_cli_returns_one_or_all_and_rejects_unknown(self):
        def run(*args):
            return subprocess.run([sys.executable, '-B', 'tools/workbench.py', 'obs', 'inspect', *args],
                                  cwd=ROOT, capture_output=True, text=True, timeout=10)
        all_agents = run()
        self.assertEqual((all_agents.returncode, all_agents.stderr), (0, ''))
        self.assertEqual(json.loads(all_agents.stdout), obs_inspect.report())
        one = run('codex')
        self.assertEqual(one.returncode, 0)
        self.assertEqual([row['id'] for row in json.loads(one.stdout)['agents']], ['codex'])
        unknown = run('unknown')
        self.assertNotEqual(unknown.returncode, 0)
        self.assertEqual(unknown.stdout, '')


if __name__ == '__main__':
    unittest.main()
