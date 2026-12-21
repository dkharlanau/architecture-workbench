"""Generate a local overview using only a disposable synthetic event store."""
from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_skills
import obs_store as store
import workbench


class DashboardTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.state = self.root / '.workbench' / 'observability'
        self.db = self.state / 'events.sqlite3'
        self.output = self.root / '.workbench' / 'observability-local.html'
        scope = patch.multiple(store, ROOT=self.root, STATE=self.state, DB=self.db)
        scope.start()
        self.addCleanup(scope.stop)
        policy = patch.dict(os.environ, WORKBENCH_OBS_RETENTION_DAYS='30')
        policy.start()
        self.addCleanup(policy.stop)

    def seed(self):
        key = store.correlation_key()
        payload = {'session_id': 'PRIVATE_SESSION', 'turn_id': 'PRIVATE_TURN',
                   'tool_use_id': 'PRIVATE_CALL', 'tool_name': 'Bash'}
        rows = []
        for kind in ('PreToolUse', 'PostToolUse'):
            data = dict(payload, hook_event_name=kind)
            row = store.correlate(store.from_codex(data), data, key)
            store.save(row)
            rows.append(row)
        unlinked = store.from_codex({'hook_event_name': 'PreToolUse'})
        store.save(unlinked)
        rows.append(unlinked)
        call = store.pseudonym(key, 'skill-demo:invocation', 'PRIVATE_SKILL')
        for row in (obs_skills.event('SkillDiscovered', '1'),
                    obs_skills.event('SkillInvoked', '1', call),
                    obs_skills.event('SkillCompleted', '1', call, 3)):
            store.save(row)
            rows.append(row)
        for source in ('mcp-client', 'mcp-sample'):
            row = dict.fromkeys(store.OPTIONAL)
            row.update(event_id=str(uuid.uuid4()), timestamp=datetime.now(timezone.utc).isoformat(),
                       event_type='McpAttempt' if source == 'mcp-client' else 'McpRequest', source=source,
                       schema_version=2, provenance='synthetic', trace_id='a' * 64,
                       span_id=('b' if source == 'mcp-client' else 'c') * 64,
                       parent_span_id='b' * 64 if source == 'mcp-sample' else None,
                       mcp_server=store.MCP_SERVER, mcp_tool=store.CREDIT_TOOL, duration_ms=12,
                       status='error', error_category='timeout' if source == 'mcp-client' else 'integration',
                       retry_count=0 if source == 'mcp-client' else None,
                       outcome='not_saved' if source == 'mcp-sample' else None)
            store.save(row)
            rows.append(row)
        expired = store.from_codex({'hook_event_name': 'SessionStart'})
        expired['timestamp'] = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('INSERT INTO events VALUES (?, ?, ?)',
                       (expired['event_id'], expired['timestamp'], json.dumps(expired)))
        rows.append(expired)
        return rows

    def cli(self):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, 'argv', ['workbench.py', 'obs', 'dashboard']), \
                redirect_stdout(out), redirect_stderr(err):
            code = workbench.main()
        return code, out.getvalue(), err.getvalue()

    def test_snapshot_aggregates_observations_without_identifiers(self):
        import obs_dashboard
        rows = self.seed()
        before = self.db.read_bytes()
        report = obs_dashboard.snapshot()
        self.assertEqual(report['events'], 8)
        self.assertEqual(report['sources'], {'codex-hook': 3, 'mcp-client': 1, 'mcp-sample': 1, 'skill-demo': 3})
        self.assertEqual(report['observed_session_keys'], 1)
        self.assertEqual(report['missing_hook_session_ids'], 1)
        self.assertEqual(report['hook_calls']['paired'], 1)
        self.assertEqual(report['hook_calls']['unlinked_events'], 1)
        self.assertEqual(report['skills']['1']['completed'], 1)
        self.assertEqual(report['skills']['1']['invoked'], 1)
        self.assertEqual(report['mcp_server'][store.CREDIT_TOOL],
                         {'requests': 1, 'errors': 1, 'failure_categories': {'integration': 1},
                          'p50_ms': 12, 'p95_ms': 12})
        self.assertEqual(report['mcp_clients'][store.CREDIT_TOOL],
                         {'attempts': 1, 'timeouts': 1, 'tool_errors': 0, 'retries': 0})
        self.assertIsNone(report['backend_verified'])
        for row in rows:
            for field in ('event_id', 'session_id', 'task_id', 'correlation_id', 'timestamp', 'trace_id', 'span_id', 'parent_span_id'):
                if row[field]:
                    self.assertNotIn(row[field], json.dumps(report))
        self.assertNotIn('PRIVATE_', json.dumps(report))
        self.assertEqual(before, self.db.read_bytes())

    def test_cli_generates_private_aggregate_page(self):
        rows = self.seed()
        before = self.db.read_bytes()
        code, _, err = self.cli()
        self.assertEqual((code, err), (0, ''))
        self.assertTrue(self.output.is_file())
        if os.name == 'posix':
            self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)
        html = self.output.read_text()
        self.assertIn("connect-src 'none'", html)
        self.assertIn('name="referrer" content="no-referrer"', html)
        report = json.loads(re.search(r'const data = (.*?);\n', html).group(1))['observability']['local']
        self.assertEqual(report['events'], 8)
        self.assertEqual(report['hook_calls']['paired'], 1)
        for row in rows:
            for field in ('event_id', 'session_id', 'task_id', 'correlation_id', 'timestamp', 'trace_id', 'span_id', 'parent_span_id'):
                if row[field]:
                    self.assertNotIn(row[field], html)
        self.assertNotIn('PRIVATE_', html)
        self.assertEqual(before, self.db.read_bytes())

    def test_invalid_expired_row_does_not_replace_previous_page(self):
        self.seed()
        event = store.from_codex({'hook_event_name': 'SessionStart'})
        event.update(event_id=str(uuid.uuid4()), timestamp=(datetime.now(timezone.utc)-timedelta(days=31)).isoformat(),
                     attributes={'prompt': 'PRIVATE_SECRET'})
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('INSERT INTO events VALUES (?, ?, ?)',
                       (event['event_id'], event['timestamp'], json.dumps(event)))
        self.output.write_text('previous page')
        before = self.db.read_bytes()
        code, out, err = self.cli()
        self.assertEqual(code, 1)
        self.assertNotIn('PRIVATE_SECRET', out + err)
        self.assertEqual(self.output.read_text(), 'previous page')
        self.assertEqual(before, self.db.read_bytes())

    def test_empty_store_is_unknown_not_a_production_zero(self):
        import obs_dashboard
        report = obs_dashboard.snapshot()
        self.assertEqual(report['events'], 0)
        self.assertIsNone(report['skills'])
        self.assertIsNone(report['backend_verified'])
        self.assertFalse(self.state.exists())

    def test_symlinked_output_is_not_followed(self):
        self.seed()
        target = self.root / 'private-file'
        target.write_text('do not change')
        self.output.symlink_to(target)
        code, _, _ = self.cli()
        self.assertEqual(code, 1)
        self.assertEqual(target.read_text(), 'do not change')
