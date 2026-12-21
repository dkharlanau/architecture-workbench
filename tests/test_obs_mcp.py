"""Optional protocol test: install the MCP SDK to exercise real stdio."""
import asyncio
from contextlib import closing
import json
import sqlite3
from unittest.mock import patch
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


@unittest.skipUnless(importlib.util.find_spec('mcp'), 'optional MCP SDK not installed')
class MCPTest(unittest.TestCase):
    def test_stdio_health_reports_only_summary(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'tools').mkdir()
            for name in ('obs_store.py', 'obs_mcp.py', 'obs_traces.py', 'obs_export.py', 'obs_coverage.py'):
                shutil.copy(ROOT / 'tools' / name, root / 'tools' / name)
            script = "import obs_store; obs_store.save(obs_store.from_codex({'hook_event_name':'SessionStart'}))"
            subprocess.run([sys.executable, '-c', script], cwd=root,
                           env={**os.environ, 'PYTHONPATH': str(root / 'tools')}, check=True)

            path = root / '.workbench' / 'observability' / 'events.sqlite3'
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("INSERT INTO events VALUES ('expired','2000-01-01T00:00:00Z','private')")
            before = path.read_bytes()

            async def exercise():
                params = StdioServerParameters(command=sys.executable, args=[str(root / 'tools' / 'obs_mcp.py')])
                async with stdio_client(params) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        tools = await session.list_tools()
                        self.assertEqual({tool.name for tool in tools.tools},
                                         {'observability_health', 'list_traces', 'get_trace', 'compare_runs',
                                          'inspect_telemetry_coverage'})
                        self.assertTrue(all(tool.annotations.readOnlyHint for tool in tools.tools))
                        self.assertTrue(all(tool.annotations.openWorldHint is False for tool in tools.tools))
                        result = await session.call_tool('observability_health', {})
                        self.assertFalse(result.isError)
                        self.assertEqual(result.structuredContent['events'], 1)
                        self.assertEqual(result.structuredContent['sources'], {'codex-hook': 1})
                        self.assertNotIn('session_id', str(result.structuredContent))
                        listing = await session.call_tool('list_traces', {})
                        self.assertEqual(listing.structuredContent['state'], 'empty')
                        coverage = await session.call_tool('inspect_telemetry_coverage', {})
                        self.assertEqual(coverage.structuredContent['state'], 'unavailable')
            asyncio.run(exercise())
            self.assertEqual(before, path.read_bytes())

    def test_stdio_compares_runs_without_counting_both_sides_as_requests(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        import obs_store as store
        import uuid
        from datetime import datetime, timezone

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'tools').mkdir()
            for name in ('obs_store.py', 'obs_mcp.py', 'obs_traces.py', 'obs_export.py', 'obs_coverage.py'):
                shutil.copy(ROOT / 'tools' / name, root / 'tools' / name)
            state = root / '.workbench' / 'observability'
            path = state / 'events.sqlite3'
            with patch.multiple(store, ROOT=root, STATE=state, DB=path):
                for trace, server_durations, first_error in [('a', (20, 40), True), ('f', (10, 30), False)]:
                    for retry, duration in enumerate(server_durations):
                        for source in ('mcp-client', 'mcp-sample'):
                            error = ('timeout' if source == 'mcp-client' and retry == 0 else
                                     'integration' if source == 'mcp-sample' and retry == 0 and first_error else None)
                            event = dict.fromkeys(store.OPTIONAL)
                            event.update(event_id=str(uuid.uuid4()), timestamp=datetime.now(timezone.utc).isoformat(),
                                         event_type='McpAttempt' if source == 'mcp-client' else 'McpRequest',
                                         source=source, schema_version=2, provenance='synthetic',
                                         trace_id=trace * 64, span_id=('b' if retry == 0 else 'd') * 64 if source == 'mcp-client'
                                         else ('c' if retry == 0 else 'e') * 64,
                                         parent_span_id=('b' if retry == 0 else 'd') * 64 if source == 'mcp-sample' else None,
                                         mcp_server=store.MCP_SERVER, mcp_tool=store.CREDIT_TOOL,
                                         duration_ms=1000 if source == 'mcp-client' else duration,
                                         status='error' if error else 'ok', error_category=error,
                                         retry_count=retry if source == 'mcp-client' else None,
                                         outcome=(None if source == 'mcp-client' else
                                                  'not_saved' if error else 'repeat' if retry else 'saved'))
                            store.save(event)
                event = dict.fromkeys(store.OPTIONAL)
                event.update(event_id=str(uuid.uuid4()), timestamp=datetime.now(timezone.utc).isoformat(),
                             event_type='McpAttempt', source='mcp-client', schema_version=2,
                             provenance='synthetic', trace_id='9' * 64, span_id='8' * 64,
                             mcp_server=store.MCP_SERVER, mcp_tool=store.CREDIT_TOOL,
                             duration_ms=5, status='ok', retry_count=0)
                store.save(event)
            before = path.read_bytes()

            async def exercise():
                params = StdioServerParameters(command=sys.executable, args=[str(root / 'tools/obs_mcp.py')])
                async with stdio_client(params) as streams:
                    async with ClientSession(*streams) as session:
                        await session.initialize()
                        listing = (await session.call_tool('list_traces', {})).structuredContent
                        first, second, client_only = [row['trace'] for row in listing['traces']]
                        result = (await session.call_tool('compare_runs', {'before': first, 'after': second})).structuredContent
                        self.assertEqual(result['state'], 'available')
                        tool = 'simulate_return_credit'
                        self.assertEqual(result['before']['server'][tool]['requests'], 2)
                        self.assertEqual(result['before']['clients'][tool]['attempts'], 2)
                        self.assertEqual(result['before']['server'][tool]['failure_categories'], {'integration': 1})
                        self.assertEqual(result['before']['server'][tool]['error_rate'], 0.5)
                        self.assertEqual(result['after']['server'][tool]['errors'], 0)
                        self.assertEqual(result['delta']['server'][tool],
                                         {'requests': 0, 'errors': -1, 'error_rate': -0.5, 'p50_ms': -10, 'p95_ms': -10})
                        self.assertEqual(result['delta']['clients'][tool]['timeouts'], 0)
                        incomplete = (await session.call_tool('compare_runs', {'before': first, 'after': client_only})).structuredContent
                        self.assertEqual(incomplete['after']['server'], {})
                        self.assertEqual(incomplete['delta']['server'][tool]['requests'], -2)
                        self.assertIsNone(incomplete['delta']['server'][tool]['p50_ms'])
                        self.assertIsNone(incomplete['delta']['server'][tool]['p95_ms'])
                        self.assertIsNone(incomplete['delta']['server'][tool]['error_rate'])
                        for private in ('a' * 64, 'f' * 64, first, second):
                            self.assertNotIn(private, str(result))
                        missing = await session.call_tool('compare_runs', {'before': first, 'after': '0' * 16})
                        self.assertEqual(missing.structuredContent['state'], 'not_found')
                        bad = await session.call_tool('compare_runs', {'before': 'PRIVATE_SECRET', 'after': second})
                        self.assertEqual(bad.structuredContent['state'], 'invalid_token')
                        self.assertNotIn('PRIVATE_SECRET', str(bad.structuredContent))
            asyncio.run(exercise())
            self.assertEqual(before, path.read_bytes())

    def test_stdio_trace_discovery_is_read_only_and_sanitized(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'tools').mkdir()
            for name in ('obs_store.py', 'obs_mcp.py', 'obs_traces.py', 'obs_export.py', 'obs_coverage.py'):
                shutil.copy(ROOT / 'tools' / name, root / 'tools' / name)
            script = '''
import obs_store as store, uuid
from datetime import datetime, timezone
def save(source, span, parent, kind):
    e = dict.fromkeys(store.OPTIONAL)
    e.update(event_id=str(uuid.uuid4()), timestamp=datetime.now(timezone.utc).isoformat(),
             event_type=kind, source=source, schema_version=2, provenance='synthetic',
             trace_id='a'*64, span_id=span*64, parent_span_id=parent*64 if parent else None,
             mcp_server=store.MCP_SERVER, mcp_tool=store.CREDIT_TOOL, duration_ms=3,
             status='ok', retry_count=0 if source == 'mcp-client' else None,
             outcome='saved' if source == 'mcp-sample' else None)
    store.save(e)
save('mcp-client', 'b', None, 'McpAttempt')
save('mcp-sample', 'c', 'b', 'McpRequest')
'''
            subprocess.run([sys.executable, '-c', script], cwd=root,
                           env={**os.environ, 'PYTHONPATH': str(root / 'tools')}, check=True)
            path = root / '.workbench' / 'observability' / 'events.sqlite3'
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("INSERT INTO events VALUES ('expired','2000-01-01T00:00:00Z','PRIVATE_SECRET')")
            before = path.read_bytes()

            async def exercise():
                params = StdioServerParameters(command=sys.executable, args=[str(root / 'tools' / 'obs_mcp.py')])
                async with stdio_client(params) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        listing = (await session.call_tool('list_traces', {})).structuredContent
                        self.assertEqual(listing['state'], 'available')
                        self.assertEqual(len(listing['traces']), 1)
                        self.assertEqual(listing['traces'][0]['spans'], 2)
                        token = listing['traces'][0]['trace']
                        result = (await session.call_tool('get_trace', {'trace': token})).structuredContent
                        self.assertEqual(result['state'], 'available')
                        self.assertEqual(result['timeline'][1]['parent'], 'span-1')
                        self.assertEqual(result['timeline'][1]['relationship'], 'linked')
                        for secret in ('a' * 64, 'b' * 64, 'c' * 64, 'PRIVATE_SECRET'):
                            self.assertNotIn(secret, str(listing) + str(result))
                        self.assertEqual((await session.call_tool('get_trace', {'trace': '0' * 16})).structuredContent['state'], 'not_found')
                        self.assertEqual((await session.call_tool('get_trace', {'trace': 'PRIVATE_SECRET'})).structuredContent['state'], 'invalid_token')
            asyncio.run(exercise())
            self.assertEqual(before, path.read_bytes())

    def test_stdio_coverage_reports_only_aggregate_observed_links(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        import obs_store as store
        import uuid
        from datetime import datetime, timezone

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'tools').mkdir()
            for name in ('obs_store.py', 'obs_mcp.py', 'obs_traces.py', 'obs_export.py', 'obs_coverage.py'):
                shutil.copy(ROOT / 'tools' / name, root / 'tools' / name)
            state = root / '.workbench' / 'observability'
            path = state / 'events.sqlite3'
            with patch.multiple(store, ROOT=root, STATE=state, DB=path):
                for source in ('mcp-client', 'mcp-sample'):
                    event = dict.fromkeys(store.OPTIONAL)
                    event.update(event_id=str(uuid.uuid4()), timestamp=datetime.now(timezone.utc).isoformat(),
                                 event_type='McpAttempt' if source == 'mcp-client' else 'McpRequest',
                                 source=source, schema_version=2, provenance='synthetic', trace_id='a' * 64,
                                 span_id=('b' if source == 'mcp-client' else 'c') * 64,
                                 parent_span_id='b' * 64 if source == 'mcp-sample' else None,
                                 mcp_server=store.MCP_SERVER, mcp_tool=store.CREDIT_TOOL, duration_ms=1,
                                 status='ok', retry_count=0 if source == 'mcp-client' else None,
                                 outcome='saved' if source == 'mcp-sample' else None)
                    store.save(event)
            before = path.read_bytes()

            async def exercise():
                params = StdioServerParameters(command=sys.executable, args=[str(root / 'tools/obs_mcp.py')])
                async with stdio_client(params) as streams:
                    async with ClientSession(*streams) as session:
                        await session.initialize()
                        reply = await session.call_tool('inspect_telemetry_coverage', {})
                        self.assertFalse(reply.isError)
                        report = reply.structuredContent
                        self.assertEqual(report['state'], 'available')
                        self.assertEqual(report['coverage']['mcp']['resolved_server_parents'],
                                         {'numerator': 1, 'denominator': 1, 'fraction': 1.0})
                        self.assertEqual(report['coverage']['mcp']['fully_linked_observed_traces'], 1)
                        self.assertIsNone(report['coverage']['expected_operations'])
                        for raw in ('a' * 64, 'b' * 64, 'c' * 64):
                            self.assertNotIn(raw, str(report))
            asyncio.run(exercise())
            self.assertEqual(before, path.read_bytes())

    def test_trace_store_failures_and_limits_are_explicit(self):
        import obs_mcp
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / '.workbench' / 'observability'
            db = state / 'events.sqlite3'
            with patch.multiple(obs_mcp.obs_store, ROOT=root, STATE=state, DB=db):
                self.assertEqual(obs_mcp.list_traces().state, 'empty')
                state.mkdir(parents=True)
                db.write_bytes(b'PRIVATE_SECRET' * 100)
                self.assertEqual(obs_mcp.list_traces().state, 'unavailable')
                self.assertNotIn('PRIVATE_SECRET', str(obs_mcp.get_trace('0' * 16)))
                db.unlink()
                with closing(obs_mcp.obs_store.connect()) as connection, connection:
                    event = obs_mcp.obs_store.from_codex({'hook_event_name': 'SessionStart'})
                    connection.execute('INSERT INTO events VALUES (?, ?, ?)',
                                       (event['event_id'], event['timestamp'], json.dumps(event)))
                with patch.object(obs_mcp, 'MAX_EVENTS', 0):
                    self.assertEqual(obs_mcp.list_traces().state, 'limit_exceeded')
                with closing(sqlite3.connect(db)) as connection, connection:
                    connection.execute("UPDATE events SET payload = 'PRIVATE_SECRET'")
                self.assertEqual(obs_mcp.list_traces().state, 'unavailable')

    def test_trace_size_limits_and_index_mismatch(self):
        import obs_mcp
        import uuid
        from datetime import datetime, timezone
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / '.workbench' / 'observability'
            db = state / 'events.sqlite3'
            with patch.multiple(obs_mcp.obs_store, ROOT=root, STATE=state, DB=db):
                store = obs_mcp.obs_store
                for span in ('b', 'c'):
                    event = dict.fromkeys(store.OPTIONAL)
                    event.update(event_id=str(uuid.uuid4()), timestamp=datetime.now(timezone.utc).isoformat(),
                                 event_type='McpAttempt', source='mcp-client', schema_version=2,
                                 provenance='synthetic', trace_id='a' * 64, span_id=span * 64,
                                 mcp_server=store.MCP_SERVER, mcp_tool=store.CREDIT_TOOL,
                                 duration_ms=1, status='ok', retry_count=0)
                    store.save(event)
                token = obs_mcp.list_traces().traces[0].trace
                with patch.object(obs_mcp, 'MAX_TRACES', 0):
                    self.assertEqual(obs_mcp.list_traces().state, 'limit_exceeded')
                with patch.object(obs_mcp, 'MAX_SPANS', 1):
                    self.assertEqual(obs_mcp.get_trace(token).state, 'limit_exceeded')
                    self.assertEqual(obs_mcp.compare_runs(token, token).state, 'limit_exceeded')
                duplicate = dict(event, event_id=str(uuid.uuid4()))
                store.save(duplicate)
                self.assertEqual(obs_mcp.compare_runs(token, token).state, 'ambiguous')
                with patch.dict(os.environ, WORKBENCH_OBS_RETENTION_DAYS='invalid'):
                    self.assertEqual(obs_mcp.list_traces().state, 'unavailable')
                with closing(sqlite3.connect(db)) as connection, connection:
                    connection.execute("UPDATE events SET timestamp = '2099-01-01T00:00:00Z'")
                self.assertEqual(obs_mcp.list_traces().state, 'unavailable')

    def test_client_parent_and_server_metrics_over_stdio(self):
        import obs_demo
        report = obs_demo.run_demo()
        self.assertEqual(report['linked_server_spans'], 3)
        self.assertEqual(report['mcp_trace']['state'], 'available')
        self.assertEqual([row['relationship'] for row in report['mcp_trace']['timeline']],
                         ['missing parent'] * 3)
        self.assertNotIn('trace_id', str(report['mcp_trace']))
        self.assertFalse(report['health']['backend_verified'])
        stats = report['health']['sample_tools']
        self.assertEqual(stats['simulate_sap_idoc_validation']['requests'], 2)
        self.assertEqual(stats['simulate_sap_idoc_validation']['failure_categories'], {'validation': 1})
        self.assertEqual(stats['simulate_integration_error']['failure_categories'], {'integration': 1})
        self.assertNotIn('trace_id', str(report['health']))
        self.assertEqual(len({e['trace_id'] for e in report['events']}), 1)
        self.assertEqual(len({e['parent_span_id'] for e in report['events']}), 3)
        for event in report['events']:
            self.assertNotIn('quantity', str(event))
            self.assertNotIn('route unavailable', str(event))
            if importlib.util.find_spec('jsonschema'):
                import jsonschema
                schema = json.loads((ROOT / 'labs/ai-observability/event-v2.schema.json').read_text())
                jsonschema.validate(event, schema)

    def test_bad_context_starts_new_trace_and_storage_failure_is_harmless(self):
        import obs_sample
        from types import SimpleNamespace
        for header in (None, 'private', '00-' + '0'*32 + '-' + '1'*16 + '-01',
                       '00-' + '1'*32 + '-' + '0'*16 + '-01'):
            trace, parent = obs_sample.trace_context(header)
            self.assertIsNone(parent)
            self.assertEqual(len(trace), 32)
        ctx = SimpleNamespace(request_context=SimpleNamespace(meta=None))
        with patch.object(obs_sample, 'record', side_effect=sqlite3.OperationalError('locked')):
            self.assertEqual(obs_sample.simulate_sap_idoc_validation(1, ctx), 'Quantity accepted')
            with self.assertRaisesRegex(RuntimeError, 'Simulated route unavailable'):
                obs_sample.simulate_integration_error(ctx)

    def test_unreadable_store_returns_no_payload(self):
        import obs_mcp
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'events.sqlite3'
            db.write_bytes(b'private' * 200)
            with patch.multiple(obs_mcp.obs_store, ROOT=Path(directory), STATE=Path(directory), DB=db):
                health = obs_mcp.observability_health()
                self.assertEqual(health.state, 'unavailable')
                self.assertIsNone(health.events)
                self.assertNotIn('private', str(health))
