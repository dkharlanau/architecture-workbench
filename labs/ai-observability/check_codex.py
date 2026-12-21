"""Opt-in protocol check in a disposable project. Starts no model turn."""
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
from contextlib import closing

LAB = Path(__file__).resolve().parent
TOOLS = LAB.parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
import obs_store


def request(process, number, method, **params):
    message = {'method': method, 'params': params}
    if number:
        message['id'] = number
    process.stdin.write(json.dumps(message) + '\n')
    process.stdin.flush()
    if number:
        for line in process.stdout:
            reply = json.loads(line)
            if reply.get('id') == number and 'result' in reply:
                return reply['result']
            if reply.get('id') == number and 'error' in reply:
                raise RuntimeError(f"{method} failed with code {reply['error']['code']}")
        raise RuntimeError(f'No response to {method}. Check the app-server version and timeout.')


def probe(process, root):
    request(process, 1, 'initialize', clientInfo={'name': 'workbench_lab', 'version': '1'},
            capabilities={'experimentalApi': True})
    request(process, None, 'initialized')
    hooks = request(process, 2, 'hooks/list', cwds=[str(root)])['data'][0]['hooks']
    found = {h['eventName'].lower() for h in hooks if h['source'] == 'project' and h['enabled']}
    expected = json.loads((root / '.codex/hooks.json').read_text())['hooks']
    if found != {name.lower() for name in expected}:
        raise RuntimeError('Unexpected project hook inventory')
    thread = request(process, 3, 'thread/start', cwd=str(root), ephemeral=True,
                     sandbox='read-only')['thread']['id']
    trace, parent = secrets.token_hex(16), secrets.token_hex(8)
    call = request(process, 4, 'mcpServer/tool/call', threadId=thread, server='workbench_demo',
                   tool='simulate_sap_idoc_validation', arguments={'quantity': 4},
                   _meta={'traceparent': f'00-{trace}-{parent}-01'})
    if call.get('isError') or 'Quantity accepted' not in str(call.get('content')):
        raise RuntimeError('Synthetic validation failed')
    health = request(process, 5, 'mcpServer/tool/call', threadId=thread, server='workbench_health',
                     tool='observability_health', arguments={})['structuredContent']
    if health['sources'].get('mcp-sample') != 1:
        raise RuntimeError('Expected one recorded request')
    coverage = request(process, 6, 'mcpServer/tool/call', threadId=thread, server='workbench_health',
                       tool='inspect_telemetry_coverage', arguments={})['structuredContent']
    if (coverage['state'] != 'available' or coverage['coverage']['mcp']['server_spans'] != 1
            or coverage['coverage']['mcp']['server_parent_states']['unobserved_parent'] != 1
            or coverage['coverage']['expected_operations'] is not None):
        raise RuntimeError('Unexpected coverage result')
    path = root / '.workbench/observability/events.sqlite3'
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        key = db.execute("SELECT value FROM metadata WHERE key='correlation_key'").fetchone()[0]
        events = [json.loads(row[0]) for row in db.execute('SELECT payload FROM events')]
    event, = [e for e in events if e['source'] == 'mcp-sample']
    linked = (event['trace_id'] == obs_store.pseudonym(key, 'trace', trace)
              and event['parent_span_id'] == obs_store.pseudonym(key, 'span', parent))
    return {'hooks_discovered': len(found), 'hook_trust': sorted({h['trustStatus'] for h in hooks}),
            'model_turns': 0, 'synthetic_requests': 1, 'traceparent_preserved': linked,
            'health': health, 'coverage': coverage}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        root = home / 'example'
        (root / '.codex').mkdir(parents=True)
        (root / '.git').mkdir()
        (root / 'tools').mkdir()
        for name in ('obs_store.py', 'obs_sample.py', 'obs_mcp.py', 'obs_traces.py', 'obs_export.py', 'obs_coverage.py'):
            shutil.copy(TOOLS / name, root / 'tools')
        shutil.copy(LAB / 'codex-hooks.example.json', root / '.codex/hooks.json')
        (home / 'config.toml').write_text(
            f'[projects.{json.dumps(str(root))}]\ntrust_level="trusted"\n[analytics]\nenabled=false\n')
        config = []
        for name, script in [('workbench_demo', 'obs_sample.py'), ('workbench_health', 'obs_mcp.py')]:
            config.extend([f'[mcp_servers.{name}]', f'command = {json.dumps(sys.executable)}',
                           f'args = ["tools/{script}"]', f'cwd = {json.dumps(str(root))}'])
        config.append('[mcp_servers.workbench_demo.env]\nWORKBENCH_OBS_ENABLE = "1"')
        (root / '.codex/config.toml').write_text('\n'.join(config))
        env = dict(PATH=os.environ['PATH'], HOME=tmp, CODEX_HOME=tmp)
        with subprocess.Popen(['codex', 'app-server', '--stdio'], cwd=root, env=env, text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            timeout = threading.Timer(40, proc.kill)
            timeout.start()
            try:
                report = probe(proc, root)
            finally:
                proc.terminate()
                timeout.cancel()
        print(json.dumps(report, indent=2))
        if not report['traceparent_preserved']:
            raise RuntimeError('Client did not preserve trace context')


if __name__ == '__main__':
    main()
