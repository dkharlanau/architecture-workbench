import sys
import unittest
import io
import json
from contextlib import redirect_stdout
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import obs_traces


def event(span, parent=None, second=0):
    return dict(trace_id='private-trace', span_id=span, parent_span_id=parent,
                timestamp=f'2026-01-01T00:00:{second:02d}+00:00', source='mcp-sample',
                mcp_tool='simulate_return_credit', duration_ms=4, status='ok',
                error_category=None, retry_count=None)


class TraceTests(unittest.TestCase):
    def test_out_of_order_tree_and_privacy(self):
        traces = obs_traces.groups([event('private-child', 'private-root', 2), event('private-root', second=1)])
        result = obs_traces.view(traces[0])
        self.assertEqual(result['timeline'][1]['parent'], 'span-1')
        self.assertEqual(result['tree'][0]['children'][0]['span'], 'span-2')
        self.assertNotIn('private', str(result))
        self.assertEqual(result['timeline'][0]['attempt'], 'unknown')

    def test_missing_duplicate_and_cycle(self):
        rows = [event('a', 'b'), event('b', 'a', 1), event('c', 'missing', 2),
                event('d', second=3), event('d', second=4), event('e', 'd', 5)]
        result = obs_traces.view(rows)
        self.assertEqual([r['relationship'] for r in result['timeline']],
                         ['cyclic parent', 'cyclic parent', 'missing parent', 'duplicate span ID',
                          'duplicate span ID', 'ambiguous parent'])
        self.assertEqual(len(result['tree']), 6)

    def test_empty_list(self):
        self.assertEqual(obs_traces.listing(obs_traces.groups([])), [])

    def test_partial_trace_keeps_missing_outcome_unknown(self):
        report = obs_traces.view([event('server', 'missing')])
        self.assertEqual(report['timeline'][0]['outcome'], 'unknown')
        self.assertEqual(report['timeline'][0]['relationship'], 'missing parent')

    def test_selection_survives_other_traces_expiring(self):
        a = event('a')
        b = dict(event('b', second=1), trace_id='other-private-trace')
        both = obs_traces.groups([a, b])
        token = obs_traces.listing(both)[1]['trace']
        self.assertNotIn('private', token)
        self.assertEqual(obs_traces.select(obs_traces.groups([b]), token), [b])
        with self.assertRaisesRegex(ValueError, 'unavailable'):
            obs_traces.select(obs_traces.groups([a]), token)
        with self.assertRaisesRegex(ValueError, 'ambiguous'):
            obs_traces.select([both[1], both[1]], token)

    def test_cli_selection_after_expiry(self):
        import workbench
        a = event('a')
        b = dict(event('b', second=1), trace_id='other-private-trace')
        output = io.StringIO()
        with patch.object(sys, 'argv', ['workbench.py', 'obs', 'traces']), \
             patch.object(workbench.obs_store, 'list_events', return_value=[a, b]), redirect_stdout(output):
            self.assertEqual(workbench.main(), 0)
        token = json.loads(output.getvalue())[1]['trace']
        output = io.StringIO()
        with patch.object(sys, 'argv', ['workbench.py', 'obs', 'trace', token]), \
             patch.object(workbench.obs_store, 'list_events', return_value=[b]), redirect_stdout(output):
            self.assertEqual(workbench.main(), 0)
        self.assertEqual(len(json.loads(output.getvalue())['timeline']), 1)
        self.assertNotIn('private', output.getvalue())
