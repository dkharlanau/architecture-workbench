"""The doctor inspects only controlled project metadata and never echoes values."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_doctor
import workbench


class DoctorTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)

    def config(self, path, body):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(body))
        return file

    def test_scoped_configuration_and_environment_are_sanitized(self):
        self.config('.codex/hooks.json', {'hooks': {
            'PreToolUse': [{'hooks': [{'type': 'command', 'command': 'python3 tools/obs_store.py codex'}]}],
            'PostToolUseFailure': [{'hooks': [{'type': 'command', 'command': 'python3 tools/obs_store.py codex'}]}],
            'PRIVATE_EVENT': [{'hooks': [{'type': 'command', 'command': 'PRIVATE_SECRET'}]}]}})
        self.config('.claude/settings.local.json', {'disableAllHooks': True, 'hooks': {
            'PostToolUse': [{'hooks': [{'type': 'command', 'command': 'python3 tools/obs_store.py'}]}]}})
        env = {'OTEL_EXPORTER_OTLP_HEADERS': 'PRIVATE_SECRET', 'OTEL_PRIVATE_SECRET': 'private',
               'OTEL_TRACES_EXPORTER': 'PRIVATE_SECRET', 'OTEL_METRICS_EXPORTER': 'otlp',
               'WORKBENCH_OBS_ENABLE': '1'}
        with patch.object(obs_doctor.shutil, 'which', return_value=None):
            report = obs_doctor.report(root=self.root, environ=env)
        self.assertEqual(report['project_hooks']['codex']['state'], 'configured')
        self.assertEqual(report['project_hooks']['codex']['workbench_events'], ['PreToolUse'])
        self.assertEqual(report['project_hooks']['claude_local']['state'], 'configured')
        self.assertTrue(report['project_hooks']['claude_local']['declared_disabled'])
        self.assertEqual(report['project_hooks']['claude_project']['state'], 'absent')
        self.assertEqual(set(report['otel_environment_names_present']),
                         {'OTEL_EXPORTER_OTLP_HEADERS', 'OTEL_TRACES_EXPORTER', 'OTEL_METRICS_EXPORTER'})
        self.assertEqual(report['otel_exporter_settings'],
                         {'traces': 'other_or_multiple', 'metrics': 'otlp', 'logs': 'unknown'})
        self.assertTrue(report['documented']['codex_project_hooks'])
        self.assertTrue(report['local_recording_opt_in'])
        self.assertEqual(report['local_export'], 'implemented')
        self.assertEqual(report['locally_verified'], 'unknown')
        self.assertEqual(report['backend_verified'], 'unknown')
        self.assertNotIn('PRIVATE_', json.dumps(report))
        self.assertNotIn(str(self.root), json.dumps(report))

    def test_malformed_oversized_and_symlinked_files_are_not_echoed(self):
        file = self.config('.codex/hooks.json', {'hooks': {}})
        file.write_text('PRIVATE_SECRET')
        self.assertEqual(obs_doctor.project_hooks(self.root, '.codex/hooks.json', 'codex')['state'], 'invalid')
        file.write_text('x' * 70000)
        self.assertEqual(obs_doctor.project_hooks(self.root, '.codex/hooks.json', 'codex')['state'], 'unavailable')
        file.unlink()
        target = self.root / 'private'
        target.write_text('PRIVATE_SECRET')
        file.symlink_to(target)
        result = obs_doctor.project_hooks(self.root, '.codex/hooks.json', 'codex')
        self.assertEqual(result['state'], 'unavailable')
        self.assertNotIn('PRIVATE_SECRET', str(result))

    def test_versions_are_opt_in_and_output_is_strictly_filtered(self):
        with patch.object(obs_doctor.shutil, 'which', return_value='/fake/tool'), \
             patch.object(obs_doctor, 'version', return_value='1.2.3') as probe:
            default = obs_doctor.report(root=self.root, environ={})
            probe.assert_not_called()
            self.assertTrue(all(value == 'not_checked' for value in default['versions'].values()))
            report = obs_doctor.report(root=self.root, environ={}, probe_versions=True)
            self.assertEqual(report['versions']['codex'], '1.2.3')
            self.assertTrue(probe.called)
        self.assertEqual(obs_doctor.parse_version('codex 0.179.0-alpha.5.1\n'), '0.179.0-alpha.5.1')
        self.assertIsNone(obs_doctor.parse_version('codex 1.2.3-PRIVATE_SECRET'))
        self.assertIsNone(obs_doctor.parse_version('PRIVATE_SECRET 1.2.3'))
        self.assertEqual(obs_doctor.exporter_setting({'OTEL_TRACES_EXPORTER': 'prometheus'},
                                                      'OTEL_TRACES_EXPORTER'), 'other_or_multiple')

    @unittest.skipUnless(os.name == 'posix', 'synthetic executable requires POSIX')
    def test_version_probe_uses_disposable_home_and_no_secret_environment(self):
        executable = self.root / 'fake-codex'
        executable.write_text('#!/bin/sh\n[ -z "$PRIVATE_SECRET" ] || exit 1\nprintf "codex 1.2.3\\n"\n')
        executable.chmod(executable.stat().st_mode | stat.S_IXUSR)
        with patch.dict(os.environ, PRIVATE_SECRET='private-value'):
            self.assertEqual(obs_doctor.version(executable), '1.2.3')
        executable.write_text('#!/bin/sh\nprintf "%0200d" 0\n')
        self.assertIsNone(obs_doctor.version(executable))
        executable.write_text('#!/bin/sh\n/bin/sleep 10\n')
        self.assertIsNone(obs_doctor.version(executable))

    def test_human_and_json_cli_contain_no_private_values(self):
        report = obs_doctor.report(root=self.root, environ={})
        with patch.object(workbench.observability, 'doctor', return_value=report):
            for extra in ([], ['--human']):
                output = io.StringIO()
                with patch.object(sys, 'argv', ['workbench.py', 'obs', 'doctor', *extra]), redirect_stdout(output):
                    self.assertEqual(workbench.main(), 0)
                self.assertNotIn('PRIVATE_', output.getvalue())
                if not extra:
                    self.assertEqual(json.loads(output.getvalue()), report)
                else:
                    self.assertIn('Backend verification: unknown', output.getvalue())

    @unittest.skipUnless(os.name == 'posix', 'synthetic executable requires POSIX')
    def test_cli_in_disposable_checkout_and_optional_version_probe(self):
        (self.root / 'tools').mkdir()
        (self.root / 'factory').mkdir()
        (self.root / 'bin').mkdir()
        for name in ('workbench.py', 'workshop.py', 'observability.py', 'obs_doctor.py', 'obs_store.py'):
            shutil.copy(ROOT / 'tools' / name, self.root / 'tools' / name)
        shutil.copy(ROOT / 'catalog.json', self.root / 'catalog.json')
        shutil.copy(ROOT / 'factory/cases.json', self.root / 'factory/cases.json')
        config = self.config('.codex/hooks.json', {'hooks': {
            'Stop': [{'hooks': [{'type': 'command', 'command': 'python3 tools/obs_store.py codex'}]}],
            'PRIVATE_EVENT': [{'hooks': [{'type': 'command', 'command': 'PRIVATE_SECRET'}]}]}})
        fake = self.root / 'bin' / 'codex'
        fake.write_text('#!/bin/sh\n[ -z "$PRIVATE_SECRET" ] || exit 1\nprintf "codex 1.2.3\\n"\n')
        fake.chmod(0o700)
        before = config.read_bytes()
        env = dict(os.environ, PATH=str(self.root / 'bin'), PRIVATE_SECRET='private-value',
                   OTEL_EXPORTER_OTLP_HEADERS='PRIVATE_SECRET')
        base = [sys.executable, '-B', 'tools/workbench.py', 'obs', 'doctor']
        result = subprocess.run(base, cwd=self.root, env=env, capture_output=True, text=True, timeout=10)
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        report = json.loads(result.stdout)
        self.assertEqual(report['project_hooks']['codex']['workbench_events'], ['Stop'])
        self.assertEqual(report['versions']['codex'], 'not_checked')
        self.assertNotIn('PRIVATE_', result.stdout)
        self.assertNotIn('private-value', result.stdout)
        checked = subprocess.run(base + ['--probe-versions', '--human'], cwd=self.root, env=env,
                                 capture_output=True, text=True, timeout=10)
        self.assertEqual((checked.returncode, checked.stderr), (0, ''))
        self.assertIn('codex: detected; version 1.2.3', checked.stdout)
        self.assertNotIn('PRIVATE_', checked.stdout)
        self.assertEqual(config.read_bytes(), before)
        self.assertFalse((self.root / '.workbench').exists())
