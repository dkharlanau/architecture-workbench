"""Exercise the example commands in a disposable checkout, never a user's hook store."""
import importlib.util
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import sqlite3
from contextlib import closing, redirect_stderr, redirect_stdout
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'labs' / 'ai-observability'
sys.path.insert(0, str(ROOT / 'tools'))
import obs_store as store


class ProjectHooks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / 'tools').mkdir()
        shutil.copy(ROOT / 'tools' / 'obs_store.py', self.root / 'tools')
        state = self.root / '.workbench' / 'observability'
        patches = patch.multiple(store, ROOT=self.root, STATE=state, DB=state / 'events.sqlite3')
        patches.start()
        self.addCleanup(patches.stop)
        policy = patch.dict(os.environ, WORKBENCH_OBS_RETENTION_DAYS='30')
        policy.start()
        self.addCleanup(policy.stop)
        self.config = json.loads((LAB / 'codex-hooks.example.json').read_text())['hooks']

    def send(self, name, raw=None, enabled='1', **overrides):
        command = self.config[name][0]['hooks'][0]['command']
        args = shlex.split(command)
        self.assertEqual(args, ['python3', 'tools/obs_store.py', 'codex'])
        payload = dict(hook_event_name=name, cwd=str(self.root), session_id='private-session',
                       turn_id='private-turn', tool_use_id='private-tool', tool_name='Bash',
                       prompt='private-text', tool_response='private-result')
        payload.update(overrides)
        result = subprocess.run([sys.executable, *args[1:]], cwd=self.root,
                                env={**os.environ, 'WORKBENCH_OBS_ENABLE': enabled},
                                input=raw or json.dumps(payload), text=True, capture_output=True,
                                check=True, timeout=5)
        self.assertEqual((result.stdout.strip(), result.stderr), ('{}', ''))

    def test_configured_commands_and_session_reuse(self):
        for name in self.config:
            self.send(name)
        self.send('PreToolUse', session_id='second')
        self.send('PostToolUse', session_id=None)
        events = store.list_events()
        self.assertEqual(len(events), 8)
        self.assertNotIn('private-', str(events))
        self.assertNotIn(str(self.root), str(events))
        report = store.timeline(events)
        self.assertEqual(report['calls'], dict(paired=1, incomplete=1, ambiguous=0, unlinked_events=1))
        self.assertEqual([r['turn'] for r in report['hook_timeline']], [1]*6 + [2, None])
        self.assertNotIn(events[0]['session_id'], str(report))
        self.send('PostToolUse')
        self.assertEqual(store.timeline(store.list_events())['calls']['ambiguous'], 1)

    def test_demo_uses_separate_database(self):
        import obs_demo
        report = obs_demo.hook_demo()
        self.assertEqual(report['calls'], dict(paired=1, incomplete=1, ambiguous=0, unlinked_events=1))
        self.assertEqual([r['session'] for r in report['hook_timeline']], [1, 2, 1, None])
        self.assertFalse(store.DB.exists())

    def test_no_opt_in_wrong_project_or_malformed_fails_open(self):
        self.send('Stop', enabled='0')
        self.send('Stop', cwd=str(ROOT))
        for raw in ('{', '[' * 2000, 'x' * 65537, '{"hook_event_name":[]}'):
            self.send('Stop', raw=raw)
        with patch.dict(os.environ, WORKBENCH_OBS_RETENTION_DAYS='-1'):
            self.send('Stop')
        self.assertFalse(store.DB.exists())

    def test_only_known_mcp_names_and_source_scoping(self):
        tool = 'mcp__workbench_demo__simulate_sap_idoc_validation'
        self.send('PreToolUse', tool_name=tool)
        self.send('PostToolUse', tool_name='mcp__private-org__private-tool')
        a, b = store.list_events()
        self.assertEqual(a['mcp_tool'], 'simulate_sap_idoc_validation')
        self.assertIsNone(b['mcp_tool'])
        self.assertNotIn('private-', str(b))
        payload = dict(hook_event_name='PreToolUse', tool_name=tool, session_id='private-session',
                       tool_use_id='private-tool')
        claude = store.correlate(store.from_claude(payload), payload, store.correlation_key())
        self.assertNotEqual(a['session_id'], claude['session_id'])
        self.assertNotEqual(a['correlation_id'], claude['correlation_id'])
        with self.assertRaises(ValueError):
            store.save(dict(a, mcp_server='unknown'))

    def test_retention_refuses_unknown_or_inconsistent_age_without_partial_deletion(self):
        valid = store.from_codex({'hook_event_name': 'Stop'})
        valid['timestamp'] = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat()
        bad = store.from_codex({'hook_event_name': 'Stop'})
        with closing(store.connect()) as db, db:
            db.execute('INSERT INTO events VALUES (?, ?, ?)', (valid['event_id'], valid['timestamp'], json.dumps(valid)))
            db.execute('INSERT INTO events VALUES (?, ?, ?)', (bad['event_id'], 'PRIVATE_SECRET', json.dumps(bad)))
        for stamp in ('PRIVATE_SECRET', '2000-01-01T00:00:00Z'):
            with self.subTest(stamp=stamp):
                with closing(sqlite3.connect(store.DB)) as db, db:
                    db.execute('UPDATE events SET timestamp=? WHERE id=?', (stamp, bad['event_id']))
                with self.assertRaisesRegex(ValueError, 'Retention unavailable') as raised:
                    store.cleanup()
                self.assertNotIn('PRIVATE_SECRET', str(raised.exception))
                with closing(sqlite3.connect(store.DB)) as db:
                    self.assertEqual(db.execute('SELECT count(*) FROM events').fetchone()[0], 2)
                self.send('Stop')  # Telemetry fails open; the agent hook still returns successfully.
                self.assertEqual(store.privacy_check()['state'], 'invalid')
        import workbench
        for options in ([], ['--every-seconds', '1']):
            out, err = io.StringIO(), io.StringIO()
            with patch.object(sys, 'argv', ['workbench.py', 'obs', 'prune', *options]), \
                    redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(workbench.main(), 1)
            self.assertEqual(out.getvalue(), '')
            self.assertIn('Retention unavailable', err.getvalue())
            self.assertNotIn('PRIVATE_SECRET', err.getvalue())

    def test_expiration_on_write_read_and_scheduled_sweep(self):
        self.assertEqual(store.cleanup()['removed'], 0)
        self.assertFalse(store.DB.exists())
        old = store.from_codex(dict(hook_event_name='Stop'))
        old['timestamp'] = (datetime.now(timezone.utc)-timedelta(days=31)).isoformat()
        self.assertFalse(store.save(old))
        def seed():
            with closing(sqlite3.connect(store.DB)) as db, db:
                db.execute('INSERT INTO events VALUES (?, ?, ?)',
                           (old['event_id'], old['timestamp'], json.dumps(old)))
        seed()
        self.send('Stop')
        with closing(sqlite3.connect(store.DB)) as db, db:
            self.assertEqual(db.execute('SELECT count(*) FROM events').fetchone()[0], 1)
        seed()
        self.assertEqual(len(store.list_events()), 1)
        seed()
        self.assertEqual(store.cleanup(), {'removed': 1, 'retention_days': 30})
        self.assertEqual(store.cleanup()['removed'], 0)

    def test_idle_sweep_in_a_separate_process(self):
        # Copy only the modules and catalog needed for the command.
        for script in ('workbench.py', 'workshop.py', 'observability.py', 'obs_demo.py'):
            shutil.copy(ROOT / 'tools' / script, self.root / 'tools')
        shutil.copy(ROOT / 'catalog.json', self.root)
        (self.root / 'factory').mkdir()
        shutil.copy(ROOT / 'factory' / 'cases.json', self.root / 'factory')
        self.send('Stop')
        with subprocess.Popen([sys.executable, 'tools/workbench.py', 'obs', 'prune',
                               '--every-seconds', '1'], cwd=self.root,
                              stdout=subprocess.PIPE, text=True) as proc:
            try:
                import threading
                watchdog = threading.Timer(8, proc.kill)
                watchdog.start()
                self.assertEqual(json.loads(proc.stdout.readline())['removed'], 0)
                with closing(sqlite3.connect(store.DB)) as db, db:
                    event = json.loads(db.execute('SELECT payload FROM events').fetchone()[0])
                    event['timestamp'] = '2000-01-01T00:00:00Z'
                    db.execute('UPDATE events SET timestamp=?, payload=?', (event['timestamp'], json.dumps(event)))
                self.assertEqual(json.loads(proc.stdout.readline())['removed'], 1)
            finally:
                watchdog.cancel()
                proc.terminate()
        with closing(sqlite3.connect(store.DB)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM events").fetchone()[0], 0)

    def test_inclusive_cutoff_with_offset(self):
        now = datetime(2026, 5, 1, tzinfo=timezone.utc)
        with closing(sqlite3.connect(':memory:')) as db, db:
            db.execute('CREATE TABLE events(id TEXT PRIMARY KEY, timestamp TEXT, payload TEXT)')
            for stamp in ['2026-04-01T02:00:00+02:00', '2026-04-01T01:59:59+02:00']:
                event = store.from_codex({'hook_event_name': 'Stop'})
                event['timestamp'] = stamp
                db.execute('INSERT INTO events VALUES (?, ?, ?)', (event['event_id'], stamp, json.dumps(event)))
            self.assertEqual(store.prune(db, now), 1)
            self.assertEqual(db.execute('SELECT timestamp FROM events').fetchone()[0],
                             '2026-04-01T02:00:00+02:00')

    @unittest.skipUnless(importlib.util.find_spec('jsonschema'), 'optional JSON Schema validator')
    def test_schema_matches_runtime(self):
        from jsonschema import Draft202012Validator
        schema = json.loads((LAB / 'event-v2.schema.json').read_text())
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
        self.send('PreToolUse')
        event = store.list_events()[0]
        validator.validate(event)
        validator.validate(store.from_claude({'hook_event_name': 'PostToolUseFailure'}))
        for bad in (dict(event, task_id='raw'), dict(event, mcp_tool='private'),
                    dict(event, attributes={'prompt': 'private'})):
            self.assertFalse(validator.is_valid(bad))
            with self.assertRaises(ValueError):
                store.validate(bad)
