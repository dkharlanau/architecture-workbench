"""Local MCP timeout and retry exercise. Run via workbench.py obs credit-demo."""
import asyncio
from contextlib import closing
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid

import obs_store as store


def run_demo():
    """Isolate the client, servers, ledger and correlation key from project state."""
    if not importlib.util.find_spec('mcp'):
        raise ValueError('The optional credit demo needs mcp==1.30.0 in this Python environment')
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        tools = root / 'tools'
        tools.mkdir()
        for name in ('obs_credit.py', 'obs_store.py', 'obs_sample.py', 'obs_mcp.py', 'obs_demo.py',
                     'obs_traces.py', 'obs_export.py', 'obs_coverage.py'):
            shutil.copyfile(Path(__file__).with_name(name), tools / name)
        shutil.copyfile(store.ROOT / 'labs/return-deadline/lab.py', tools / 'return_ledger.py')
        try:
            result = subprocess.run([sys.executable, '-B', 'tools/obs_credit.py', 'client'],
                                    cwd=root, capture_output=True, text=True, timeout=45,
                                    env={'WORKBENCH_OBS_RETENTION_DAYS': '30'})
        except subprocess.TimeoutExpired as exc:
            raise ValueError('Credit demo exceeded its execution limit') from exc
        if result.returncode:
            raise ValueError('Credit demo could not verify the local MCP calls and saved credits')
        return json.loads(result.stdout)


def serve(mode, scenario):
    from mcp.server.fastmcp import Context, FastMCP
    from obs_sample import measure

    server = FastMCP(store.MCP_SERVER)

    @server.tool()
    def simulate_return_credit(reference: str, ctx: Context) -> str:
        """Record one synthetic credit in a disposable ledger."""
        with measure(ctx, store.CREDIT_TOOL) as observation:
            with closing(sqlite3.connect(store.ROOT / scenario / 'credits.db')) as db:
                return_ledger.create_ledger(db)
                if mode == 'before':
                    observation['outcome'] = 'not_saved'
                    raise RuntimeError('Simulated stop before commit')
                minute = 6 if mode == 'retry' else 3
                result = return_ledger.credit(db, (reference, 'fixture-order', 800), minute)
                if result == 'conflict':
                    raise ValueError('Credit conflict')
                observation['outcome'] = result
                return 'Synthetic response ' + result

    server.run(transport='stdio')


class DropToolReply:
    """Pass through initialization. Drop exactly one tool result on the client side."""
    def __init__(self, stream):
        self.stream = stream
        self.dropped = False

    async def __aenter__(self):
        await self.stream.__aenter__()
        return self

    async def __aexit__(self, *args):
        return await self.stream.__aexit__(*args)

    async def __aiter__(self):
        from mcp.types import JSONRPCResponse
        async for packet in self.stream:
            if not isinstance(packet, Exception):
                message = packet.message.root
                if isinstance(message, JSONRPCResponse) and 'content' in message.result and not self.dropped:
                    self.dropped = True
                    continue
            yield packet


def record_client(trace, span, retry, duration, error):
    key = store.correlation_key()
    event = dict.fromkeys(store.OPTIONAL)
    event.update(event_id=str(uuid.uuid4()), timestamp=datetime.now(timezone.utc).isoformat(),
                 schema_version=2, provenance='synthetic', source='mcp-client',
                 event_type='McpAttempt', mcp_server=store.MCP_SERVER, mcp_tool=store.CREDIT_TOOL,
                 trace_id=store.pseudonym(key, 'trace', trace),
                 span_id=store.pseudonym(key, 'span', span), retry_count=retry,
                 duration_ms=duration, status='error' if error else 'ok', error_category=error)
    store.save(event)


async def attempt(folder, mode, reference, trace, span):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from mcp.shared.exceptions import McpError

    retry = mode == 'retry'
    params = StdioServerParameters(command=sys.executable, args=['-B', str(Path(__file__).resolve()), mode, folder.name],
                                   cwd=store.ROOT, env={'WORKBENCH_OBS_ENABLE': '1',
                                                    'WORKBENCH_OBS_RETENTION_DAYS': '30'})
    async with stdio_client(params) as (read, write):
        stream = read if retry else DropToolReply(read)
        async with ClientSession(stream, write) as client:
            await client.initialize()
            start = time.monotonic_ns()
            try:
                reply = await client.call_tool(store.CREDIT_TOOL, {'reference': reference},
                                               read_timeout_seconds=timedelta(seconds=5 if retry else 1),
                                               meta={'traceparent': f'00-{trace}-{span}-01'})
            except McpError as exc:
                if retry or exc.error.code != 408 or not stream.dropped:
                    raise
                error = 'timeout'
            else:
                error = 'tool' if reply.isError else None
            elapsed = (time.monotonic_ns() - start) // 1_000_000
            record_client(trace, span, int(retry), elapsed, error)
    # Both stdio contexts have closed. Inspect the business store independently.
    with closing(sqlite3.connect((folder / 'credits.db').as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT id, order_id, cents, minute FROM credits').fetchall()
    if len(rows) > 1 or any(row[:3] != (reference, 'fixture-order', 800) for row in rows):
        raise ValueError('Unexpected ledger contents')
    return {'credits': len(rows), 'saved_minute': rows[0][3] if rows else None}


def link_attempts(events):
    """Match explicit parent IDs within one trace, independent of arrival order."""
    for event in events:
        store.validate(event)
    if (len(events) != 4 or len({e['trace_id'] for e in events}) != 1
            or len({e['span_id'] for e in events}) != 4
            or any(e['mcp_tool'] != store.CREDIT_TOOL for e in events)):
        raise ValueError('Expected four distinct spans for a single credit trace')
    clients = {e['retry_count']: e for e in events if e['source'] == 'mcp-client'}
    servers = {e['parent_span_id']: e for e in events if e['source'] == 'mcp-sample'}
    if (set(clients) != {0, 1} or len(servers) != 2
            or set(servers) != {e['span_id'] for e in clients.values()}):
        raise ValueError('Missing or ambiguous credit attempt links')
    pairs = []
    for retry in (0, 1):
        client = clients[retry]
        server = servers[client['span_id']]
        pairs.append({'attempt': retry + 1, 'client': client['error_category'] or 'ok',
                      'server': server['error_category'] or 'ok', 'outcome': server['outcome']})
    return pairs


def replay(report):
    """Keep only the measured counts and the fixed vocabulary needed for the offline lesson."""
    health = report['health']
    server = health['sample_tools'][store.CREDIT_TOOL]
    return {'synthetic': report['synthetic'], 'transport': report['transport'],
            'client': health['clients'][store.CREDIT_TOOL],
            'server': {k: server[k] for k in ('requests', 'errors')},
            'cases': report['cases']}


def trace_lesson(report):
    """Explain the two disposable traces without retaining their identifiers."""
    import obs_traces

    cases = {}
    for events in obs_traces.groups(report['events']):
        pairs = link_attempts(events)
        first = pairs[0]['outcome']
        name = {'not_saved': 'before', 'saved': 'after'}.get(first)
        if not name or name in cases:
            raise ValueError('Cannot identify both credit traces')
        expected = report['cases'][name]
        if any(any(pair[key] != row[key] for key in ('attempt', 'client', 'server', 'outcome'))
               for pair, row in zip(pairs, expected)) or len(expected) != len(pairs):
            raise ValueError('Trace and ledger summary disagree')
        cases[name] = {'outcome': expected, 'trace': obs_traces.view(events)}
    if set(cases) != {'before', 'after'}:
        raise ValueError('Expected two credit traces')
    return {'synthetic': True, 'cases': cases, 'comparison': report['comparison'],
            'note': 'Each tree is a separate local trace. Business minutes are simulated.'}


async def exercise():
    from obs_demo import read_comparison, read_health
    import obs_traces

    cases = {}
    trace_tokens = {}
    private = []
    key = store.correlation_key()
    for mode in ('before', 'after'):
        folder = store.ROOT / mode
        folder.mkdir()
        reference = 'fixture-return-' + secrets.token_hex(12)
        trace, first, second = secrets.token_hex(16), secrets.token_hex(8), secrets.token_hex(8)
        private.extend((reference, trace, first, second))
        snapshots = [await attempt(folder, mode, reference, trace, first),
                     await attempt(folder, 'retry', reference, trace, second)]
        events = [e for e in store.list_events() if e['trace_id'] == store.pseudonym(key, 'trace', trace)]
        trace_tokens[mode] = obs_traces.token(events)
        pairs = link_attempts(events)
        for index, span in enumerate((first, second)):
            if not any(e['retry_count'] == index and e['span_id'] == store.pseudonym(key, 'span', span)
                       for e in events):
                raise ValueError('Unexpected client span')
            pairs[index].update(snapshots[index])
        cases[mode] = pairs
    events = store.list_events()
    health = await read_health(store.ROOT)
    comparison = await read_comparison(store.ROOT, trace_tokens['before'], trace_tokens['after'])
    if (len(events) != 8 or health['sources'] != {'mcp-sample': 4, 'mcp-client': 4}
            or health['sample_tools'][store.CREDIT_TOOL]['requests'] != 4
            or health['clients'][store.CREDIT_TOOL] != dict(attempts=4, retries=2, timeouts=2, tool_errors=0)):
        raise ValueError('Unexpected MCP counts')
    first = comparison['before']['server'][store.CREDIT_TOOL]
    second = comparison['after']['server'][store.CREDIT_TOOL]
    if (first['requests'], first['errors'], second['requests'], second['errors']) != (2, 1, 2, 0):
        raise ValueError('MCP comparison disagrees with observed server calls')
    if any(comparison[side]['clients'][store.CREDIT_TOOL]['timeouts'] != 1 for side in ('before', 'after')):
        raise ValueError('MCP comparison disagrees with observed client timeouts')
    report = {'synthetic': True, 'transport': 'stdio', 'export': 'disabled',
              'cases': cases, 'health': health, 'comparison': comparison, 'events': events}
    expected = {
        'before': [('timeout', 'integration', 'not_saved', 0, None), ('ok', 'ok', 'saved', 1, 6)],
        'after': [('timeout', 'ok', 'saved', 1, 3), ('ok', 'ok', 'repeat', 1, 3)]
    }
    for name, steps in cases.items():
        if [(s['client'], s['server'], s['outcome'], s['credits'], s['saved_minute'])
                for s in steps] != expected[name]:
            raise ValueError('Credit trace disagrees with expected ledger observations')
    if any(value in json.dumps(report) for value in private):
        raise ValueError('Raw identity in credit report')
    return report


if __name__ == '__main__':
    # Only the disposable copy includes this dependency.
    import return_ledger
    if sys.argv[1:] == ['client']:
        print(json.dumps(asyncio.run(exercise())))
    elif len(sys.argv) == 3 and sys.argv[1] in ('before', 'after', 'retry') and sys.argv[2] in ('before', 'after'):
        serve(*sys.argv[1:])
