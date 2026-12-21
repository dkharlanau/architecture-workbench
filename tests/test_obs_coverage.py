"""Coverage describes observed evidence, never the unknown total activity."""
from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_coverage
import obs_dashboard
import obs_store as store
import workbench


class CoverageTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        state = self.root / '.workbench' / 'observability'
        scope = patch.multiple(store, ROOT=self.root, STATE=state, DB=state / 'events.sqlite3')
        scope.start()
        self.addCleanup(scope.stop)
        policy = patch.dict(os.environ, WORKBENCH_OBS_RETENTION_DAYS='30')
        policy.start()
        self.addCleanup(policy.stop)

    def mcp(self, trace, span, source, parent=None, tool=store.CREDIT_TOOL):
        row = dict.fromkeys(store.OPTIONAL)
        row.update(event_id=str(uuid.uuid4()), timestamp=datetime.now(timezone.utc).isoformat(),
                   event_type='McpAttempt' if source == 'mcp-client' else 'McpRequest',
                   source=source, schema_version=2, provenance='synthetic', trace_id=trace * 64,
                   span_id=span * 64, parent_span_id=parent * 64 if parent else None,
                   mcp_server=store.MCP_SERVER, mcp_tool=tool, duration_ms=3, status='ok',
                   retry_count=0 if source == 'mcp-client' else None,
                   outcome='saved' if source == 'mcp-sample' and tool == store.CREDIT_TOOL else None)
        store.save(row)
        return row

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
        for kind in ('PreToolUse', 'SessionStart'):
            row = store.from_codex({'hook_event_name': kind})
            store.save(row)
            rows.append(row)
        rows.extend([
            self.mcp('a', 'b', 'mcp-client'), self.mcp('a', 'c', 'mcp-sample', 'b'),
            self.mcp('d', 'e', 'mcp-client'), self.mcp('1', '2', 'mcp-sample'),
            self.mcp('3', '4', 'mcp-sample', '5'), self.mcp('6', '7', 'mcp-client'),
            self.mcp('6', '8', 'mcp-sample', '7', 'simulate_sap_idoc_validation'),
            self.mcp('9', '0', 'mcp-client'), self.mcp('9', '0', 'mcp-client'),
            self.mcp('9', 'f', 'mcp-sample', '0'),
        ])
        return rows

    def test_observed_denominators_and_parent_states(self):
        rows = self.seed()
        before = store.DB.read_bytes()
        report = obs_coverage.report()
        self.assertEqual(report['retention_days'], 30)
        hooks = report['hooks']
        self.assertEqual(hooks['tool_events'], 3)
        self.assertEqual(hooks['session_identity'], {'numerator': 2, 'denominator': 3, 'fraction': 2 / 3})
        self.assertEqual(hooks['call_identity'], {'numerator': 2, 'denominator': 3, 'fraction': 2 / 3})
        self.assertEqual(hooks['calls']['paired'], 1)
        self.assertEqual(hooks['calls']['unlinked_events'], 1)
        mcp = report['mcp']
        self.assertEqual((mcp['traces'], mcp['client_attempts'], mcp['server_spans']), (6, 5, 5))
        self.assertEqual(mcp['server_parent_states'],
                         {'resolved': 1, 'missing_parent': 1, 'unobserved_parent': 1, 'conflict': 1, 'ambiguous': 1})
        self.assertEqual(mcp['resolved_server_parents'], {'numerator': 1, 'denominator': 5, 'fraction': .2})
        self.assertEqual(mcp['clients_without_resolved_server'], 4)
        self.assertEqual(mcp['fully_linked_observed_traces'], 1)
        self.assertIsNone(report['expected_operations'])
        for row in rows:
            for field in ('event_id', 'timestamp', 'trace_id', 'span_id', 'session_id', 'correlation_id'):
                if row[field]:
                    self.assertNotIn(row[field], json.dumps(report))
        self.assertNotIn('PRIVATE_', json.dumps(report))
        self.assertEqual(before, store.DB.read_bytes())
        self.assertEqual(obs_dashboard.snapshot()['coverage'], report)

    def test_empty_denominators_are_unknown(self):
        report = obs_coverage.report()
        self.assertEqual(report['hooks']['session_identity'], {'numerator': 0, 'denominator': 0, 'fraction': None})
        self.assertIsNone(report['mcp']['resolved_server_parents']['fraction'])
        self.assertIsNone(report['expected_operations'])
        self.assertFalse(store.STATE.exists())

    def test_invalid_expired_event_prevents_cli_output(self):
        self.seed()
        bad = store.from_codex({'hook_event_name': 'SessionStart'})
        bad.update(timestamp=(datetime.now(timezone.utc) - timedelta(days=31)).isoformat(),
                   attributes={'prompt': 'PRIVATE_SECRET'})
        with closing(sqlite3.connect(store.DB)) as db, db:
            db.execute('INSERT INTO events VALUES (?, ?, ?)', (bad['event_id'], bad['timestamp'], json.dumps(bad)))
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, 'argv', ['workbench.py', 'obs', 'coverage']), redirect_stdout(out), redirect_stderr(err):
            code = workbench.main()
        self.assertEqual((code, out.getvalue()), (1, ''))
        self.assertNotIn('PRIVATE_SECRET', err.getvalue())

    def test_cli_matches_library(self):
        self.seed()
        out = io.StringIO()
        with patch.object(sys, 'argv', ['workbench.py', 'obs', 'coverage']), redirect_stdout(out):
            self.assertEqual(workbench.main(), 0)
        self.assertEqual(json.loads(out.getvalue()), obs_coverage.report())
