"""Exercise the hook command and MCP stdio with synthetic inputs in temporary stores."""
import asyncio
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile

import obs_store as store


def hook_demo():
    """Replay a reused tool ID, a lost result and an event without a session."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        (root / 'tools').mkdir()
        shutil.copyfile(Path(store.__file__), root / 'tools' / 'obs_store.py')
        for session, phase in [('A', 'PreToolUse'), ('B', 'PreToolUse'),
                               ('A', 'PostToolUse'), (None, 'PostToolUse')]:
            payload = dict(session_id=session, cwd=str(root), turn_id='turn1',
                           tool_use_id='call1', hook_event_name=phase, tool_name='Bash')
            result = subprocess.run([sys.executable, 'tools/obs_store.py', 'codex'], cwd=root,
                                    env={**os.environ, 'WORKBENCH_OBS_ENABLE': '1',
                                         'WORKBENCH_OBS_RETENTION_DAYS': '30'},
                                    input=json.dumps(payload), capture_output=True, text=True, timeout=5)
            if result.returncode or result.stdout.strip() != '{}' or result.stderr:
                raise ValueError('Unexpected hook response')
        path = root / '.workbench' / 'observability' / 'events.sqlite3'
        if not path.exists():
            raise ValueError('Hook ran without recording the fixture')
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
            events = [json.loads(row[0]) for row in db.execute('SELECT payload FROM events ORDER BY rowid')]
        if len(events) != 4:
            raise ValueError('Expected four hook observations')
        return {'synthetic': True, **store.timeline(events)}


async def exercise(root):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    def params(script):
        return StdioServerParameters(command=sys.executable, args=[str(root / 'tools' / script)],
                                     cwd=root, env={'WORKBENCH_OBS_ENABLE': '1',
                                                    'WORKBENCH_OBS_RETENTION_DAYS': '30'})

    trace = secrets.token_hex(16)
    attempts = [
        ('simulate_sap_idoc_validation', {'quantity': 4}, None),
        ('simulate_sap_idoc_validation', {'quantity': 0}, 'validation'),
        ('simulate_integration_error', {}, 'integration'),
    ]
    parents = []
    async with stdio_client(params('obs_sample.py')) as streams:
        async with ClientSession(*streams) as client:
            await client.initialize()
            for name, args, category in attempts:
                parents.append(secrets.token_hex(8))
                reply = await client.call_tool(name, args, meta={
                    'traceparent': f'00-{trace}-{parents[-1]}-01'})
                if reply.isError != bool(category):
                    raise ValueError('Unexpected MCP tool result')

    path = root / '.workbench' / 'observability' / 'events.sqlite3'
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        key = db.execute("SELECT value FROM metadata WHERE key='correlation_key'").fetchone()[0]
        events = [json.loads(row[0]) for row in db.execute('SELECT payload FROM events ORDER BY rowid')]
    if len(events) != len(attempts) or len({event['span_id'] for event in events}) != len(events):
        raise ValueError('Expected one distinct server span per request')
    for event, (tool, _, error), parent in zip(events, attempts, parents):
        store.validate(event)
        if (event['trace_id'] != store.pseudonym(key, 'trace', trace)
                or event['parent_span_id'] != store.pseudonym(key, 'span', parent)
                or event['mcp_tool'] != tool or event['error_category'] != error):
            raise ValueError('Unexpected trace context or tool observation')

    health = await read_health(root)
    if health['sources'] != {'mcp-sample': len(attempts)}:
        raise ValueError('Read-only MCP summary disagrees with the store')
    trace_view = await read_trace(root)
    if (trace_view['state'] != 'available' or len(trace_view['timeline']) != len(attempts)
            or any(row['relationship'] != 'missing parent' for row in trace_view['timeline'])):
        raise ValueError('Read-only MCP trace disagrees with the store')
    return {'synthetic': True, 'transport': 'stdio', 'linked_server_spans': len(events),
            'health': health, 'mcp_trace': trace_view, 'events': events, 'export': 'disabled'}


async def read_health(root):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=sys.executable, args=[str(root / 'tools' / 'obs_mcp.py')],
                                   cwd=root, env={'WORKBENCH_OBS_RETENTION_DAYS': '30'})
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as client:
            await client.initialize()
            result = await client.call_tool('observability_health', {})
            if result.isError or not result.structuredContent:
                raise ValueError('Read-only MCP summary unavailable')
            coverage = await client.call_tool('inspect_telemetry_coverage', {})
            if (coverage.isError or not coverage.structuredContent
                    or coverage.structuredContent['state'] != 'available'
                    or coverage.structuredContent['coverage']['events'] != result.structuredContent['events']):
                raise ValueError('Read-only MCP coverage unavailable')
            return result.structuredContent


async def read_trace(root):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=sys.executable, args=[str(root / 'tools' / 'obs_mcp.py')],
                                   cwd=root, env={'WORKBENCH_OBS_RETENTION_DAYS': '30'})
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as client:
            await client.initialize()
            listing = await client.call_tool('list_traces', {})
            if listing.isError or not listing.structuredContent or len(listing.structuredContent['traces']) != 1:
                raise ValueError('Read-only MCP trace listing unavailable')
            result = await client.call_tool('get_trace', {'trace': listing.structuredContent['traces'][0]['trace']})
            if result.isError or not result.structuredContent:
                raise ValueError('Read-only MCP trace unavailable')
            return result.structuredContent


async def read_comparison(root, before, after):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=sys.executable, args=[str(root / 'tools' / 'obs_mcp.py')],
                                   cwd=root, env={'WORKBENCH_OBS_RETENTION_DAYS': '30'})
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as client:
            await client.initialize()
            result = await client.call_tool('compare_runs', {'before': before, 'after': after})
            if result.isError or not result.structuredContent or result.structuredContent['state'] != 'available':
                raise ValueError('Read-only MCP comparison unavailable')
            return result.structuredContent


def run_demo():
    try:
        import mcp
    except ImportError as exc:
        raise ValueError('The optional MCP demo needs mcp==1.30.0 in this Python environment') from exc
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        (root / 'tools').mkdir()
        for name in ('obs_sample.py', 'obs_mcp.py', 'obs_store.py', 'obs_traces.py', 'obs_export.py', 'obs_coverage.py'):
            shutil.copyfile(Path(__file__).with_name(name), root / 'tools' / name)
        return asyncio.run(asyncio.wait_for(exercise(root), timeout=30))
