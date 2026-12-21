import json
import io
from contextlib import closing
from contextlib import redirect_stdout
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import obs_store as store


class PrivacyInspection(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / '.workbench' / 'observability'
        self.db = self.state / 'events.sqlite3'
        self.patch = patch.multiple(store, ROOT=self.root, STATE=self.state, DB=self.db)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_missing_store_does_not_create_files(self):
        self.assertEqual(store.privacy_check()['state'], 'empty')
        self.assertFalse(self.state.exists())

    def test_checks_expired_and_redacts_bad_payload(self):
        event = store.from_codex({'hook_event_name': 'SessionStart'})
        store.save(event)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('UPDATE events SET timestamp=?', ('2000-01-01T00:00:00Z',))
            bad = dict(event, attributes={'prompt':'PRIVATE_SECRET'})
            db.execute('INSERT INTO events VALUES (?, ?, ?)', ('other', '2000-01-01T00:00:00Z', json.dumps(bad)))
        before = self.db.read_bytes()
        result = store.privacy_check()
        self.assertEqual((result['state'], result['checked'], result['invalid']), ('invalid', 2, 2))
        self.assertNotIn('PRIVATE_SECRET', str(result))
        self.assertEqual(before, self.db.read_bytes())

    def test_malformed_or_unreadable_returns_no_content(self):
        self.state.mkdir(parents=True)
        self.db.write_bytes(b'PRIVATE_SECRET')
        result = store.privacy_check()
        self.assertEqual(result['state'], 'unavailable')
        self.assertNotIn('PRIVATE_SECRET', str(result))

    def test_valid_store_and_symlink(self):
        store.save(store.from_codex({'hook_event_name': 'SessionStart'}))
        self.assertEqual(store.privacy_check()['state'], 'valid')
        self.db.unlink()
        target = self.root / 'private'
        target.write_text('PRIVATE_SECRET')
        self.db.symlink_to(target)
        self.assertEqual(store.privacy_check()['state'], 'unavailable')

    def test_inconsistent_index_is_invalid_without_disclosing_content(self):
        event = store.from_codex({'hook_event_name': 'SessionStart'})
        store.save(event)
        for field, value in [('id', 'PRIVATE_SECRET'), ('timestamp', '2099-01-01T00:00:00Z')]:
            with self.subTest(field=field):
                with closing(sqlite3.connect(self.db)) as db, db:
                    db.execute('UPDATE events SET id=?, timestamp=?', (event['event_id'], event['timestamp']))
                    db.execute(f'UPDATE events SET {field}=?', (value,))
                before = self.db.read_bytes()
                result = store.privacy_check()
                self.assertEqual(result, {'state': 'invalid', 'checked': 1, 'invalid': 1})
                self.assertNotIn('PRIVATE_SECRET', str(result))
                self.assertEqual(before, self.db.read_bytes())

    def test_oversized_payload_and_excess_rows_are_bounded(self):
        store.save(store.from_codex({'hook_event_name': 'SessionStart'}))
        store.save(store.from_codex({'hook_event_name': 'SessionEnd'}))
        with patch.object(store, 'PRIVACY_MAX_ROWS', 1):
            self.assertEqual(store.privacy_check(), {'state': 'unavailable', 'checked': None, 'invalid': None})
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('UPDATE events SET payload=? WHERE rowid=1', ('PRIVATE_SECRET' * 3000,))
        result = store.privacy_check()
        self.assertEqual((result['state'], result['checked'], result['invalid']), ('invalid', 2, 1))
        self.assertNotIn('PRIVATE_SECRET', str(result))

    def test_equivalent_timestamp_offset_is_valid_and_deep_json_is_invalid(self):
        from datetime import datetime, timedelta, timezone
        event = store.from_codex({'hook_event_name': 'SessionStart'})
        store.save(event)
        offset = datetime.fromisoformat(event['timestamp']).astimezone(timezone(timedelta(hours=3))).isoformat()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('UPDATE events SET timestamp=?', (offset,))
        self.assertEqual(store.privacy_check(), {'state': 'valid', 'checked': 1, 'invalid': 0})
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('UPDATE events SET payload=?', ('[' * 2000 + '0' + ']' * 2000,))
        self.assertEqual(store.privacy_check(), {'state': 'invalid', 'checked': 1, 'invalid': 1})

    def test_cli_fails_without_echoing_invalid_data(self):
        import workbench
        self.state.mkdir(parents=True)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('CREATE TABLE events(id TEXT, timestamp TEXT, payload TEXT)')
            db.execute('INSERT INTO events VALUES (?, ?, ?)', ('invalid', 'invalid', 'PRIVATE_SECRET'))
        output = io.StringIO()
        with patch.object(sys, 'argv', ['workbench.py', 'obs', 'privacy-check']), redirect_stdout(output):
            self.assertEqual(workbench.main(), 1)
        self.assertEqual(json.loads(output.getvalue())['invalid'], 1)
        self.assertNotIn('PRIVATE_SECRET', output.getvalue())
