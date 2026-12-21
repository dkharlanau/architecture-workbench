import os
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import sqlite3
from contextlib import closing
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import observability as obs


class ObservabilityTest(unittest.TestCase):
    def test_identical_replay_and_conflicting_duplicate_are_distinct(self):
        import tempfile
        event = obs.demo()['events'][0]
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / 'events.sqlite3')
            with closing(sqlite3.connect(path)) as db:
                self.assertTrue(obs.store(db, event))
                self.assertFalse(obs.store(db, dict(reversed(list(event.items())))))
                with self.assertRaisesRegex(ValueError, 'Conflicting duplicate event ID'):
                    obs.store(db, dict(event, status='error'))
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual([json.loads(row[0]) for row in db.execute('SELECT payload FROM events')], [event])

    def test_concurrent_conflicting_inserts_do_not_replace_the_winner(self):
        import tempfile
        event = obs.demo()['events'][0]
        candidates = [event, dict(event, status='error')]
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / 'events.sqlite3')
            with closing(sqlite3.connect(path)) as db:
                db.execute('CREATE TABLE events (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
            barrier = Barrier(2)
            def insert(candidate):
                with closing(sqlite3.connect(path, timeout=5)) as db:
                    barrier.wait(timeout=5)
                    try:
                        return 'inserted' if obs.store(db, candidate) else 'replay'
                    except ValueError:
                        return 'conflict'
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(insert, candidates))
            self.assertCountEqual(results, ['inserted', 'conflict'])
            with closing(sqlite3.connect(path)) as db:
                rows = [json.loads(row[0]) for row in db.execute('SELECT payload FROM events')]
            self.assertEqual(rows, [candidates[results.index('inserted')]])

    def test_demo_reopens_and_deduplicates(self):
        result = obs.demo()
        self.assertEqual(result['stored_and_reopened'], 4)
        self.assertFalse(result['duplicate_inserted'])
        self.assertTrue(result['conflicting_duplicate_rejected'])
        events = result['events']
        self.assertTrue(all(e['parent_span_id'] == events[0]['span_id'] for e in events[1:]))
        self.assertEqual([e['event_type'] for e in events], ['task', 'tool', 'tool', 'model'])
        self.assertEqual([e['input_tokens'] for e in events], [None, None, None, 120])
        self.assertEqual([e['output_tokens'] for e in events], [None, None, None, 24])
        self.assertTrue(all(isinstance(e['duration_ms'], int) and e['duration_ms'] >= 0 for e in events))
        self.assertEqual(result['workflow']['diagnosis']['cause'], 'invalid_quantity')
        self.assertEqual(result['workflow']['usage_provenance'], 'synthetic mock report')
        self.assertEqual(result['retry_drill']['model_statuses'], ['error', 'ok'])
        self.assertTrue(result['telemetry_failure_drill']['diagnosis_unchanged'])

    def test_rejects_unallowlisted_payload_and_invalid_measurement(self):
        event = obs.demo()['events'][0]
        with closing(sqlite3.connect(':memory:')) as db, db:
            with self.assertRaises(ValueError):
                obs.store(db, dict(event, prompt='secret'))
            with self.assertRaises(ValueError):
                obs.store(db, dict(event, duration_ms=-1))

    def test_doctor_never_prints_environment_values(self):
        os.environ['OTEL_TEST_SECRET'] = 'secret-value'
        try:
            self.assertNotIn('secret-value', str(obs.doctor()))
        finally:
            del os.environ['OTEL_TEST_SECRET']


class DurableHookTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        from unittest.mock import patch
        import obs_store
        self.obs = obs_store
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.patches = [patch.object(obs_store, 'ROOT', root),
                        patch.object(obs_store, 'STATE', root / '.workbench' / 'observability'),
                        patch.object(obs_store, 'DB', root / '.workbench' / 'observability' / 'events.sqlite3')]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def test_hook_allowlist_and_reopen(self):
        event = self.obs.from_claude({'hook_event_name': 'PostToolUse', 'tool_name': 'Bash',
                                      'tool_input': {'command': 'secret'}, 'tool_response': 'private'})
        self.assertNotIn('secret', str(event))
        self.assertNotIn('private', str(event))
        self.assertTrue(self.obs.save(event))
        self.assertFalse(self.obs.save(event))
        self.assertEqual(self.obs.list_events(), [event])
        with self.assertRaises(ValueError):
            self.obs.save(dict(event, status='error'))

    def test_unknown_tool_and_skill_are_not_claimed(self):
        event = self.obs.from_claude({'hook_event_name': 'PreToolUse', 'tool_name': 'mcp__secret'})
        self.assertIsNone(event['tool_name'])
        self.assertIsNone(event['skill_id'])
        with self.assertRaises(ValueError):
            self.obs.from_claude({'hook_event_name': 'unexpected'})
        with self.assertRaises(ValueError):
            self.obs.save(dict(event, attributes={'prompt': 'secret'}))

    def test_symlink_directory_rejected(self):
        (self.obs.ROOT / '.workbench').symlink_to(self.obs.ROOT, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.obs.save(self.obs.from_claude({'hook_event_name': 'SessionStart'}))

    def test_correlation_is_keyed_and_does_not_copy_raw_ids(self):
        payload = {'hook_event_name': 'PreToolUse', 'session_id': 'private-session',
                   'tool_use_id': 'private-tool', 'tool_name': 'Bash'}
        key = self.obs.correlation_key()
        first = self.obs.correlate(self.obs.from_codex(payload), payload, key)
        payload['hook_event_name'] = 'PostToolUse'
        second = self.obs.correlate(self.obs.from_codex(payload), payload, key)
        self.assertEqual(first['session_id'], second['session_id'])
        self.assertEqual(first['correlation_id'], second['correlation_id'])
        self.assertNotIn('private-', str(first))
        self.assertNotEqual(first['session_id'], self.obs.pseudonym(b'x' * 32, 'codex-hook:session', 'private-session'))
        self.obs.save(first)
        self.obs.save(second)
        self.assertEqual(len(self.obs.list_events()), 2)

    def test_retention_on_store_access_and_invalid_policy(self):
        from datetime import datetime, timezone, timedelta
        from unittest.mock import patch
        event = self.obs.from_claude({'hook_event_name': 'SessionStart'})
        event['timestamp'] = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat()
        self.obs.save(event)
        self.assertEqual(self.obs.list_events(), [])
        with patch.dict(os.environ, {'WORKBENCH_OBS_RETENTION_DAYS': '0'}):
            with self.assertRaises(ValueError):
                self.obs.list_events()


if __name__ == '__main__':
    unittest.main()
