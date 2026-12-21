"""Synthetic MCP → local store and related OTLP → Jaeger verification."""
import asyncio
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import time
import uuid


def run(folder, collector_port, query_port):
    import requests
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
    import obs_export
    import obs_store
    from obs_jaeger import decode_id

    async def invoke(root, header):
        params = StdioServerParameters(command=sys.executable, args=[str(root / 'tools' / 'obs_sample.py')],
                                       cwd=root, env={'WORKBENCH_OBS_ENABLE': '1',
                                                      'WORKBENCH_OBS_RETENTION_DAYS': '30'})
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as client:
                await client.initialize()
                result = await client.call_tool('simulate_sap_idoc_validation', {'quantity': 4},
                                                meta={'traceparent': header})
                if (result.isError or len(result.content) != 1
                        or getattr(result.content[0], 'text', None) != 'Quantity accepted'):
                    raise ValueError('Synthetic tool failed')

    def query(trace):
        session = requests.Session()
        session.trust_env = False
        try:
            response = session.get(f'http://127.0.0.1:{query_port}/api/v3/traces/{trace}', timeout=1)
            if response.status_code == 404:
                return []
            response.raise_for_status()
            items = []
            for resource in response.json().get('result', {}).get('resourceSpans', []):
                if resource.get('resource', {}).get('attributes') != [
                        {'key': 'service.name', 'value': {'stringValue': 'workbench-synthetic'}}]:
                    raise ValueError('Unexpected backend resource')
                for scope in resource['scopeSpans']:
                    if scope.get('scope') != {'name': 'workbench.synthetic.mcp'}:
                        raise ValueError('Unexpected backend scope')
                    items.extend(scope['spans'])
            return items
        finally:
            session.close()

    def experiment(invalid):
        root = folder / ('invalid' if invalid else 'valid')
        (root / 'tools').mkdir(parents=True)
        for name in ('obs_store.py', 'obs_sample.py'):
            shutil.copyfile(Path(__file__).with_name(name), root / 'tools' / name)
        obs_store.ROOT = root
        obs_store.STATE = root / '.workbench' / 'observability'
        obs_store.DB = obs_store.STATE / 'events.sqlite3'
        session = requests.Session()
        session.trust_env = False
        exporter = OTLPSpanExporter(endpoint=f'http://127.0.0.1:{collector_port}/v1/traces',
                                    timeout=1, session=session)

        class Guard(SpanExporter):
            allowed = False
            calls = 0
            outcome = 'not_attempted'

            def export(self, spans):
                if not self.allowed:
                    self.outcome = 'blocked'
                    return SpanExportResult.FAILURE
                if (len(spans) != 1 or spans[0].name != 'workbench.mcp.client'
                        or spans[0].attributes or spans[0].events or spans[0].links):
                    self.outcome = 'blocked'
                    return SpanExportResult.FAILURE
                self.calls += 1
                result = exporter.export(spans)
                self.outcome = 'acknowledged' if result == SpanExportResult.SUCCESS else 'failed'
                return result

            def shutdown(self):
                exporter.shutdown()

        guard = Guard()
        provider = TracerProvider(resource=Resource({'service.name': 'workbench-synthetic'}))
        provider.add_span_processor(SimpleSpanProcessor(guard))
        try:
            tracer = provider.get_tracer('workbench.synthetic.mcp')
            with tracer.start_as_current_span('workbench.mcp.client', record_exception=False,
                                              set_status_on_exception=False) as span:
                context = span.get_span_context()
                trace = f'{context.trace_id:032x}'
                parent = f'{context.span_id:016x}'
                header = f'00-{trace}-{parent}-01'
                asyncio.run(invoke(root, header))
                # The MCP server has exited. Reopen its separate SQLite store.
                events = obs_export.snapshot()
                if len(events) != 1 or events[0]['source'] != 'mcp-sample':
                    raise ValueError('Unexpected local observation')
                with closing(sqlite3.connect(obs_store.DB.as_uri() + '?mode=ro', uri=True)) as db:
                    key = db.execute("SELECT value FROM metadata WHERE key='correlation_key'").fetchone()[0]
                event = events[0]
                correlated = (event['trace_id'] == obs_store.pseudonym(key, 'trace', trace)
                              and event['parent_span_id'] == obs_store.pseudonym(key, 'span', parent)
                              and event['mcp_tool'] == 'simulate_sap_idoc_validation'
                              and event['status'] == 'ok')
                if not correlated:
                    raise ValueError('Local correlation failed')
                if invalid:
                    bad = dict(event, event_id=str(uuid.uuid4()),
                               timestamp=(datetime.now(timezone.utc) - timedelta(days=31)).isoformat(),
                               attributes={'prompt': 'PRIVATE_SECRET'})
                    with closing(sqlite3.connect(obs_store.DB)) as db, db:
                        db.execute('INSERT INTO events VALUES (?, ?, ?)',
                                   (bad['event_id'], bad['timestamp'], json.dumps(bad)))
                privacy = obs_store.privacy_check()['state']
                if invalid:
                    try:
                        obs_export.snapshot()
                    except ValueError:
                        pass
                    else:
                        raise ValueError('Invalid event was accepted')
                    if privacy != 'invalid':
                        raise ValueError('Expected invalid privacy result')
                else:
                    if privacy != 'valid' or len(obs_export.snapshot()) != 1:
                        raise ValueError('Expected valid privacy result')
                    guard.allowed = True
            provider.force_flush()
        finally:
            provider.shutdown()
        if guard.outcome != ('blocked' if invalid else 'acknowledged'):
            raise ValueError('Unexpected exporter result')
        deadline = time.monotonic() + (0.5 if invalid else 8)
        spans = []
        while time.monotonic() < deadline:
            spans = query(trace)
            if spans:
                break
            time.sleep(.1)
        if invalid:
            if spans or guard.calls:
                raise ValueError('Blocked span reached backend')
        else:
            if len(spans) != 1:
                raise ValueError('Expected one backend span')
            stored = spans[0]
            if (stored.get('name') != 'workbench.mcp.client'
                    or decode_id(stored.get('traceId'), 16) != trace
                    or decode_id(stored.get('spanId'), 8) != parent
                    or stored.get('parentSpanId') or stored.get('attributes')
                    or stored.get('events') or stored.get('links')):
                raise ValueError('Backend span does not match local observation')
        return {'tool_result': 'ok', 'local_events': len(events), 'privacy': privacy,
                'sdk_export': guard.outcome, 'exporter_calls': guard.calls,
                'backend_spans': len(spans), 'correlation_verified': bool(correlated and not invalid)}

    return {'synthetic': True, 'accepted': experiment(False), 'blocked': experiment(True),
            'note': 'The local MCP server event and backend client span are distinct, related observations.'}
