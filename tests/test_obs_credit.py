"""The retry trace has a client view, a server view and independent ledger reads."""
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'labs/ai-observability'
sys.path.insert(0, str(ROOT / 'tools'))
import obs_credit
import obs_store as store


class OfflineCreditTest(unittest.TestCase):
    def test_recorded_evidence_has_only_known_fields_and_expected_outcomes(self):
        recorded = json.loads((LAB / 'credit-run.json').read_text())
        self.assertEqual(set(recorded), {'synthetic', 'transport', 'client', 'server', 'cases'})
        self.assertIs(recorded['synthetic'], True)
        self.assertEqual(recorded['transport'], 'stdio')
        self.assertEqual(recorded['client'], dict(attempts=4, timeouts=2, retries=2, tool_errors=0))
        self.assertEqual(recorded['server'], dict(requests=4, errors=1))
        self.assertEqual(set(recorded['cases']), {'before', 'after'})
        for case, first, second, minute in [('before', 'not_saved', 'saved', 6), ('after', 'saved', 'repeat', 3)]:
            self.assertEqual(recorded['cases'][case], [
                dict(attempt=1, client='timeout', server='integration' if case=='before' else 'ok',
                     outcome=first, credits=int(case=='after'), saved_minute=3 if case=='after' else None),
                dict(attempt=2, client='ok', server='ok', outcome=second, credits=1, saved_minute=minute)])

    def test_optional_dependency_error_is_actionable(self):
        with patch.object(importlib.util, 'find_spec', return_value=None):
            with self.assertRaisesRegex(ValueError, 'mcp==1.30.0'):
                obs_credit.run_demo()


@unittest.skipUnless(importlib.util.find_spec('mcp'), 'optional MCP SDK not installed')
class CreditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # No persistent checkout state is needed, even with recording disabled in this shell.
        before = store.DB.read_bytes() if store.DB.exists() else None
        with patch.dict('os.environ', WORKBENCH_OBS_ENABLE='0', WORKBENCH_OBS_RETENTION_DAYS='invalid'):
            cls.report = obs_credit.run_demo()
        after = store.DB.read_bytes() if store.DB.exists() else None
        if before != after:
            raise AssertionError('Demo changed the checkout event store')
        cls.events = cls.report['events']

    def test_real_timeouts_and_restart_match_replay(self):
        self.assertEqual(obs_credit.replay(self.report), json.loads((LAB / 'credit-run.json').read_text()))
        self.assertEqual(self.report['export'], 'disabled')
        self.assertFalse(self.report['health']['backend_verified'])
        self.assertEqual(self.report['health']['sources'], {'mcp-client': 4, 'mcp-sample': 4})
        self.assertEqual(self.report['health']['sample_tools'][store.CREDIT_TOOL]['failure_categories'],
                         {'integration': 1})
        self.assertEqual(store.timeline(self.events)['hook_timeline'], [])
        waits = [e['duration_ms'] for e in self.events if e['error_category']=='timeout']
        self.assertEqual(len(waits), 2)
        self.assertTrue(all(delay >= 950 for delay in waits))

    def test_disposable_trace_lesson(self):
        lesson = obs_credit.trace_lesson(self.report)
        self.assertEqual(set(lesson['cases']), {'before', 'after'})
        comparison = lesson['comparison']
        self.assertEqual(comparison['state'], 'available')
        self.assertEqual(comparison['delta']['server'][store.CREDIT_TOOL]['errors'], -1)
        self.assertEqual(comparison['delta']['clients'][store.CREDIT_TOOL]['timeouts'], 0)
        for name, rows in lesson['cases'].items():
            self.assertEqual(rows['outcome'], self.report['cases'][name])
            self.assertEqual(len(rows['trace']['tree']), 2)
            self.assertEqual(sum(len(root['children']) for root in rows['trace']['tree']), 2)
            timeline = rows['trace']['timeline']
            self.assertTrue(all(e['outcome'] == 'unknown' for e in timeline if e['source'] == 'mcp-client'))
            self.assertEqual({e['outcome'] for e in timeline if e['source'] == 'mcp-sample'},
                             {'not_saved', 'saved'} if name == 'before' else {'saved', 'repeat'})
        for e in self.events:
            self.assertNotIn(e['trace_id'], json.dumps(lesson))
            self.assertNotIn(e['span_id'], json.dumps(lesson))
        broken = dict(self.report, events=self.events[:-1])
        with self.assertRaises(ValueError):
            obs_credit.trace_lesson(broken)

    def test_links_ignore_arrival_order_and_reject_incomplete_or_mixed_data(self):
        traces = {e['trace_id'] for e in self.events}
        import obs_traces
        self.assertEqual(len(obs_traces.groups(self.events)), 2)
        for trace in obs_traces.groups(self.events):
            report = obs_traces.view(trace)
            self.assertEqual(len(report['tree']), 2)
            self.assertEqual(sum(len(root['children']) for root in report['tree']), 2)
            self.assertNotIn(trace[0]['trace_id'], str(report))
        self.assertEqual(len(traces), 2)
        for trace in traces:
            events = [e for e in self.events if e['trace_id']==trace]
            pairs = obs_credit.link_attempts(events[::-1])
            self.assertEqual([row['client'] for row in pairs], ['timeout', 'ok'])
            clients = [e for e in events if e['source']=='mcp-client']
            servers = [e for e in events if e['source']=='mcp-sample']
            self.assertEqual({e['span_id'] for e in clients}, {e['parent_span_id'] for e in servers})
            wrong = next(e for e in self.events if e['trace_id'] != trace)
            for broken in (events[:-1], [wrong, *events[1:]], [*clients, servers[0], servers[0]],
                           [*clients, servers[0], dict(servers[1], parent_span_id=servers[0]['parent_span_id'])]):
                with self.assertRaises(ValueError):
                    obs_credit.link_attempts(broken)

    def test_no_arguments_results_or_identifiers_in_summary(self):
        for text in ('fixture-return-', 'fixture-order', 'Synthetic response', 'Simulated stop',
                     'reference', 'traceparent', str(ROOT)):
            self.assertNotIn(text, json.dumps(self.report))
        for key in ('span_id', 'trace_id', 'event_id', 'timestamp'):
            self.assertNotIn(key, json.dumps(self.report['health']))
        for event in self.events:
            store.validate(event)
            self.assertIsNone(event['attributes'])
            self.assertIsNone(event['correlation_id'])

    @unittest.skipUnless(importlib.util.find_spec('jsonschema'), 'optional JSON Schema validator')
    def test_schema_and_runtime_enforce_observer_boundaries(self):
        from jsonschema import Draft202012Validator
        validator = Draft202012Validator(json.loads((LAB / 'event-v2.schema.json').read_text()),
                                         format_checker=Draft202012Validator.FORMAT_CHECKER)
        for event in self.events:
            validator.validate(event)
        client = next(e for e in self.events if e['source']=='mcp-client')
        server = next(e for e in self.events if e['outcome']=='saved')
        hook = store.from_codex({'hook_event_name':'PreToolUse'})
        for bad in (dict(client, outcome='saved'), dict(client, retry_count=True), dict(client, retry_count=2),
                    dict(client, error_category='validation'), dict(server, retry_count=0),
                    dict(server, outcome='raw amount'), dict(server, outcome='not_saved'),
                    dict(server, status='error', error_category='timeout'),
                    dict(hook, outcome='repeat'), dict(hook, event_type='McpAttempt')):
            self.assertFalse(validator.is_valid(bad))
            with self.assertRaises(ValueError):
                store.validate(bad)
