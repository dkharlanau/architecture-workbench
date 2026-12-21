"""Exercise local exports with synthetic events in an isolated checkout."""
from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
import csv
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_store as store
import workbench


class LocalExportTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.state = self.root / '.workbench' / 'observability'
        self.path = self.state / 'events.sqlite3'
        scope = patch.multiple(store, ROOT=self.root, STATE=self.state, DB=self.path)
        scope.start()
        self.addCleanup(scope.stop)
        policy = patch.dict(os.environ, WORKBENCH_OBS_RETENTION_DAYS='30')
        policy.start()
        self.addCleanup(policy.stop)

    def cli(self, kind):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, 'argv', ['workbench.py', 'obs', 'export', '--format', kind]), \
                redirect_stdout(out), redirect_stderr(err):
            code = workbench.main()
        return code, out.getvalue(), err.getvalue()

    def add_expired(self, invalid=False):
        event = store.from_codex({'hook_event_name': 'SessionStart'})
        event.update(event_id=str(uuid.uuid4()),
                     timestamp=(datetime.now(timezone.utc) - timedelta(days=31)).isoformat())
        if invalid:
            event['attributes'] = {'prompt': 'PRIVATE_SECRET'}
        with closing(store.connect()) as db, db:
            db.execute('INSERT INTO events VALUES (?, ?, ?)',
                       (event['event_id'], event['timestamp'], json.dumps(event)))
        return event

    def test_json_and_csv_export_unexpired_events_without_changing_store(self):
        event = store.from_codex({'hook_event_name': 'SessionStart'})
        store.save(event)
        self.add_expired()
        before = self.path.read_bytes()
        code, output, error = self.cli('json')
        self.assertEqual((code, error), (0, ''))
        self.assertEqual(json.loads(output), {'schema_version': 2, 'events': [event]})
        code, output, error = self.cli('csv')
        self.assertEqual((code, error), (0, ''))
        rows = list(csv.DictReader(io.StringIO(output)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['event_id'], event['event_id'])
        self.assertEqual(rows[0]['source'], 'codex-hook')
        self.assertEqual(rows[0]['task_id'], '')
        self.assertEqual(set(rows[0]), set(store.REQUIRED + tuple(store.OPTIONAL)))
        self.assertEqual(before, self.path.read_bytes())

    def test_expired_invalid_payload_blocks_all_formats_without_partial_output(self):
        store.save(store.from_codex({'hook_event_name': 'SessionStart'}))
        self.add_expired(invalid=True)
        before = self.path.read_bytes()
        for kind in ('json', 'csv'):
            code, output, error = self.cli(kind)
            self.assertEqual(code, 1)
            self.assertEqual(output, '')
            self.assertNotIn('PRIVATE_SECRET', error)
        self.assertEqual(before, self.path.read_bytes())

    def test_missing_store_empty_and_does_not_create_files(self):
        self.assertEqual(json.loads(self.cli('json')[1]), {'schema_version': 2, 'events': []})
        self.assertEqual(list(csv.DictReader(io.StringIO(self.cli('csv')[1]))), [])
        self.assertFalse(self.state.exists())

    def test_index_mismatch_symlink_and_invalid_retention_fail_closed(self):
        store.save(store.from_codex({'hook_event_name': 'SessionStart'}))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE events SET timestamp = '2099-01-01T00:00:00Z'")
        self.assertEqual(self.cli('json')[:2], (1, ''))
        with patch.dict(os.environ, WORKBENCH_OBS_RETENTION_DAYS='bad'):
            self.assertEqual(self.cli('csv')[:2], (1, ''))
        self.path.unlink()
        target = self.root / 'private'
        target.write_text('PRIVATE_SECRET')
        self.path.symlink_to(target)
        code, out, err = self.cli('json')
        self.assertEqual((code, out), (1, ''))
        self.assertNotIn('PRIVATE_SECRET', err)

    def test_size_limit_and_unreadable_database_emit_nothing(self):
        import obs_export
        store.save(store.from_codex({'hook_event_name': 'SessionStart'}))
        store.save(store.from_codex({'hook_event_name': 'SessionEnd'}))
        with patch.object(obs_export, 'MAX_ROWS', 1):
            self.assertEqual(self.cli('json')[:2], (1, ''))
        self.path.write_bytes(b'PRIVATE_SECRET')
        code, out, err = self.cli('csv')
        self.assertEqual((code, out), (1, ''))
        self.assertNotIn('PRIVATE_SECRET', err)

    def test_rejects_oversized_payload_without_echo(self):
        store.save(store.from_codex({'hook_event_name': 'SessionStart'}))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE events SET payload = ?', ('PRIVATE_SECRET' * 3000,))
        code, out, err = self.cli('json')
        self.assertEqual((code, out), (1, ''))
        self.assertNotIn('PRIVATE_SECRET', err)

    def test_cli_in_a_separate_checkout_process(self):
        (self.root / 'tools').mkdir()
        (self.root / 'factory').mkdir()
        for name in ('workbench.py', 'workshop.py', 'observability.py', 'obs_store.py', 'obs_export.py'):
            shutil.copy(ROOT / 'tools' / name, self.root / 'tools' / name)
        shutil.copy(ROOT / 'catalog.json', self.root / 'catalog.json')
        shutil.copy(ROOT / 'factory/cases.json', self.root / 'factory/cases.json')
        store.save(store.from_codex({'hook_event_name': 'SessionStart'}))
        before = self.path.read_bytes()
        for arguments in ([], ['--format', 'csv']):
            result = subprocess.run([sys.executable, '-B', 'tools/workbench.py', 'obs', 'export', *arguments],
                                    cwd=self.root, capture_output=True, text=True, timeout=5)
            self.assertEqual((result.returncode, result.stderr), (0, ''))
            if arguments:
                self.assertEqual(len(list(csv.DictReader(io.StringIO(result.stdout)))), 1)
            else:
                self.assertEqual(len(json.loads(result.stdout)['events']), 1)
        self.assertEqual(before, self.path.read_bytes())
