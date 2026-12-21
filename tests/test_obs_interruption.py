"""The evidence after a real local subprocess is forcibly stopped."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_interruption


class InterruptedTaskTest(unittest.TestCase):
    def test_killed_process_leaves_only_observed_child(self):
        report = obs_interruption.run_demo()
        self.assertEqual(report['complete']['stored_spans'], 4)
        self.assertEqual(report['complete']['missing_parents'], 0)
        self.assertEqual(report['interrupted']['stored_spans'], 1)
        self.assertEqual(report['interrupted']['observed_types'], ['tool'])
        self.assertEqual(report['interrupted']['missing_parents'], 1)
        self.assertEqual(report['interrupted']['task_outcome'], 'unknown')
        self.assertTrue(report['interrupted']['process_terminated'])

    def test_cli_reports_interruption(self):
        process = subprocess.run([sys.executable, '-B', 'tools/workbench.py', 'obs', 'interruption-demo'],
                                 cwd=ROOT, capture_output=True, text=True, timeout=15)
        self.assertEqual((process.returncode, process.stderr), (0, ''))
        self.assertEqual(json.loads(process.stdout)['interrupted']['task_outcome'], 'unknown')

    def test_timeout_reaps_worker(self):
        actual_popen = subprocess.Popen
        spawned = []
        def slow_worker(*_args, **kwargs):
            process = actual_popen([sys.executable, '-c', 'import time; time.sleep(60)'], **kwargs)
            spawned.append(process)
            return process
        with patch.object(obs_interruption.subprocess, 'Popen', side_effect=slow_worker), \
             patch.object(obs_interruption, 'READY_TIMEOUT', 0.05):
            with self.assertRaisesRegex(RuntimeError, 'did not become ready'):
                obs_interruption.run_demo()
        self.assertIsNotNone(spawned[0].poll())


if __name__ == '__main__':
    unittest.main()
