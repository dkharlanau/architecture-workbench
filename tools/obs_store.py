"""Project-scoped, opt-in metadata store for agent hooks and the synthetic MCP server.

No network calls. Hook input is untrusted and never stored verbatim.
"""
import json
import hashlib
import hmac
import secrets
import os
import sqlite3
from contextlib import closing
from collections import defaultdict
import sys
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / '.workbench' / 'observability'
DB = STATE / 'events.sqlite3'
# This version reserves the wider vocabulary while only accepting controlled values.
OPTIONAL = ('project_id repository git_commit environment session_id task_id trace_id span_id '
            'parent_span_id correlation_id agent_name agent_version agent_provider skill_id '
            'skill_version skill_detection_source model_name model_provider tool_name tool_type '
            'mcp_server mcp_tool duration_ms status error_category retry_count input_tokens '
            'output_tokens cached_tokens estimated_cost currency outcome evaluation_score '
            'confidence attributes').split()
REQUIRED = ('event_id', 'timestamp', 'event_type', 'source', 'schema_version', 'provenance')
HOOKS = {'SessionStart', 'SessionEnd', 'UserPromptSubmit', 'PreToolUse', 'PostToolUse',
         'PostToolUseFailure', 'Stop', 'SubagentStart', 'SubagentStop'}
TOOLS = {'Bash', 'Read', 'Write', 'Edit', 'Glob', 'Grep', 'WebFetch', 'WebSearch', 'Task', 'Agent', 'Skill', 'exec_command', 'apply_patch', 'shell'}


TOOL_EVENTS = {'PreToolUse', 'PostToolUse', 'PostToolUseFailure'}
MCP_SERVER = 'workbench_demo'
CREDIT_TOOL = 'simulate_return_credit'
MCP_TOOLS = {'simulate_sap_idoc_validation', 'simulate_integration_error', CREDIT_TOOL}
MCP_NAMES = {f'mcp__{MCP_SERVER}__{tool}': tool for tool in MCP_TOOLS}
SKILL_EVENTS = {'SkillDiscovered', 'SkillInvoked', 'SkillCompleted', 'SkillFailed'}
MAX_SNAPSHOT_ROWS = 5000
PRIVACY_MAX_ROWS = MAX_SNAPSHOT_ROWS
MAX_PAYLOAD_BYTES = 32768


def from_hook(payload, adapter):
    """Accept only documented hook names and a small known tool-name vocabulary."""
    source, agent, provider = {
        'codex': ('codex-hook', 'codex', 'openai'),
        'claude': ('claude-hook', 'claude-code', 'anthropic'),
    }[adapter]
    if (not isinstance(payload, dict) or payload.get('hook_event_name') not in HOOKS
            or (adapter == 'codex' and payload['hook_event_name'] == 'PostToolUseFailure')):
        raise ValueError('Unsupported hook event')
    name = payload['hook_event_name']
    event = dict.fromkeys(OPTIONAL)
    event.update(event_id=str(uuid.uuid4()), timestamp=datetime.now(timezone.utc).isoformat(),
                 event_type=name, source=source, schema_version=2,
                 provenance='observed', agent_name=agent, agent_provider=provider)
    # Never copy tool arguments, response, prompt, transcript path, cwd, or arbitrary tool names.
    if name in TOOL_EVENTS:
        if payload.get('tool_name') in MCP_NAMES:
            event.update(mcp_server=MCP_SERVER, mcp_tool=MCP_NAMES[payload['tool_name']])
        event['tool_name'] = payload.get('tool_name') if payload.get('tool_name') in TOOLS else None
        event['status'] = 'error' if name == 'PostToolUseFailure' else None
    return event


def from_claude(payload):
    return from_hook(payload, 'claude')


def from_codex(payload):
    return from_hook(payload, 'codex')


def pseudonym(key, namespace, value):
    if not isinstance(value, str) or len(value) > 256 or not value.strip():
        return None
    return hmac.new(key, (namespace + ':' + value).encode('utf-8'), hashlib.sha256).hexdigest()


def correlate(event, payload, key):
    # Only documented source IDs; no inferred parent-child links.
    event['session_id'] = pseudonym(key, event['source'] + ':session', payload.get('session_id'))
    session = event['session_id']
    if session:
        if event['source'] == 'codex-hook':
            event['task_id'] = pseudonym(key, session + ':turn', payload.get('turn_id'))
        if event['event_type'] in TOOL_EVENTS:
            event['correlation_id'] = pseudonym(key, session + ':tool', payload.get('tool_use_id'))
    return event


def retention_days():
    raw = os.environ.get('WORKBENCH_OBS_RETENTION_DAYS', '30')
    if not raw.isascii() or not raw.isdigit() or not 1 <= int(raw) <= 3650:
        raise ValueError('Retention must be between 1 and 3650 days')
    return int(raw)


def prune(db, now=None):
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=retention_days())
    # Hold the write lock while checking candidates, so they cannot change
    # between validation and deletion. The caller commits or rolls back.
    if not db.in_transaction:
        db.execute('BEGIN IMMEDIATE')
    candidates = db.execute(
        'SELECT id, timestamp, payload, julianday(timestamp) FROM events '
        'WHERE julianday(timestamp) IS NULL OR julianday(timestamp) < julianday(?)', (cutoff.isoformat(),))
    for identity, timestamp, payload, parsed in candidates:
        try:
            if parsed is None:
                raise ValueError('Unparseable timestamp')
            validate_stored_row(identity, timestamp, payload)
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
            raise ValueError('Retention unavailable: an expiry candidate is invalid') from None
    # SQLite parses timezone offsets rather than comparing timestamp strings.
    return db.execute('DELETE FROM events WHERE julianday(timestamp) < julianday(?)',
                      (cutoff.isoformat(),)).rowcount


def validate(event):
    if not isinstance(event, dict) or set(event) != set(REQUIRED + tuple(OPTIONAL)):
        raise ValueError('Schema fields do not match v2')
    skill = event['source'] == 'skill-demo'
    client = event['source'] == 'mcp-client'
    sample = event['source'] == 'mcp-sample' or client
    if type(event['schema_version']) is not int or event['schema_version'] != 2:
        raise ValueError('Unsupported schema version')
    if skill:
        name = event['event_type']
        terminal = name in {'SkillCompleted', 'SkillFailed'}
        if (event['provenance'] != 'synthetic' or name not in SKILL_EVENTS
                or event['skill_id'] != 'demo-diagnosis' or event['skill_version'] not in {'1', '2'}
                or event['skill_detection_source'] != ('registry' if name == 'SkillDiscovered' else 'explicit')
                or (name == 'SkillDiscovered') != (event['correlation_id'] is None)
                or event['status'] != ('ok' if name == 'SkillCompleted' else 'error' if name == 'SkillFailed' else None)
                or (terminal and (type(event['duration_ms']) is not int or not 0 <= event['duration_ms'] <= 86400000))
                or (not terminal and event['duration_ms'] is not None)):
            raise ValueError('Unsupported skill metadata')
        allowed = {'skill_id', 'skill_version', 'skill_detection_source', 'correlation_id', 'status', 'duration_ms'}
    elif sample:
        if (event['provenance'] != 'synthetic'
                or type(event['duration_ms']) is not int or not 0 <= event['duration_ms'] <= 86400000
                or event['mcp_tool'] is None or event['span_id'] is None or event['trace_id'] is None):
            raise ValueError('Unsupported sample metadata')
        allowed = {'trace_id', 'span_id', 'parent_span_id', 'duration_ms', 'status', 'error_category'}
        status = event['status'], event['error_category']
        if client:
            if (event['event_type'] != 'McpAttempt' or event['mcp_tool'] != CREDIT_TOOL
                    or event['parent_span_id'] is not None or type(event['retry_count']) is not int
                    or event['retry_count'] not in (0, 1)
                    or status not in {('ok', None), ('error', 'timeout'), ('error', 'tool')}):
                raise ValueError('Invalid MCP client attempt')
            allowed.add('retry_count')
        else:
            if (event['event_type'] != 'McpRequest' or status not in
                    {('ok', None), ('error', 'integration'), ('error', 'validation')}):
                raise ValueError('Invalid MCP server observation')
            if event['mcp_tool'] == CREDIT_TOOL:
                outcomes = {'saved', 'repeat'} if event['status'] == 'ok' else {'not_saved', None}
                if event['outcome'] not in outcomes:
                    raise ValueError('Invalid credit outcome')
                allowed.add('outcome')
    else:
        if (event['provenance'] != 'observed' or event['event_type'] not in HOOKS
                or (event['source'], event['agent_name'], event['agent_provider']) not in
                {('claude-hook', 'claude-code', 'anthropic'), ('codex-hook', 'codex', 'openai')}
                or event['tool_name'] not in TOOLS | {None} or event['status'] not in {None, 'error'}):
            raise ValueError('Unsupported hook metadata')
        allowed = {'agent_name', 'agent_provider', 'tool_name', 'status', 'session_id', 'correlation_id'}
        if event['source'] == 'codex-hook':
            allowed.add('task_id')
    if event['mcp_server'] is not None or event['mcp_tool'] is not None:
        if (event['mcp_server'] != MCP_SERVER or event['mcp_tool'] not in MCP_TOOLS
                or (not sample and event['event_type'] not in TOOL_EVENTS)):
            raise ValueError('Unsupported MCP endpoint')
        allowed.update(('mcp_tool', 'mcp_server'))
    uuid.UUID(event['event_id'])
    if datetime.fromisoformat(event['timestamp']).utcoffset() is None:
        raise ValueError('Timestamp requires a timezone')
    for field in ('session_id', 'correlation_id', 'task_id', 'trace_id', 'span_id', 'parent_span_id'):
        value = event[field]
        if value is not None and (not isinstance(value, str) or len(value) != 64 or any(c not in '0123456789abcdef' for c in value)):
            raise ValueError('Invalid pseudonymous identifier')
    if any(event[key] is not None for key in OPTIONAL if key not in allowed):
        raise ValueError('Field is reserved and must be null')
    if len(json.dumps(event)) > 8192:
        raise ValueError('Event too large')


def connect():
    # Refuse symlinked state components; only this checkout's fixed path is allowed.
    for path in (ROOT / '.workbench', STATE):
        if path.is_symlink():
            raise ValueError('Symlinked state directory is not supported')
        path.mkdir(mode=0o700, exist_ok=True)
        if not path.is_dir():
            raise ValueError('State path is not a directory')
    if DB.is_symlink():
        raise ValueError('Symlinked database is not supported')
    fd = os.open(DB, os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    os.close(fd)
    os.chmod(STATE, 0o700)
    os.chmod(DB, 0o600)
    db = sqlite3.connect(DB, timeout=1)
    db.execute('CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, timestamp TEXT NOT NULL, payload TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value BLOB NOT NULL)')
    return db


def correlation_key():
    with closing(connect()) as db, db:
        db.execute('INSERT OR IGNORE INTO metadata VALUES (?, ?)', ('correlation_key', secrets.token_bytes(32)))
        return db.execute('SELECT value FROM metadata WHERE key = ?', ('correlation_key',)).fetchone()[0]


def save(event):
    validate(event)
    with closing(connect()) as db, db:
        now = datetime.now(timezone.utc)
        prune(db, now)
        if datetime.fromisoformat(event['timestamp']) < now - timedelta(days=retention_days()):
            return False
        previous = db.execute('SELECT payload FROM events WHERE id = ?', (event['event_id'],)).fetchone()
        payload = json.dumps(event, sort_keys=True)
        if previous:
            if previous[0] != payload:
                raise ValueError('Conflicting duplicate event ID')
            return False
        db.execute('INSERT INTO events VALUES (?, ?, ?)', (event['event_id'], event['timestamp'], payload))
    return True


def cleanup():
    days = retention_days()
    removed = 0
    if DB.exists():
        with closing(connect()) as db, db:
            removed = prune(db)
    return {'retention_days': days, 'removed': removed}


def validate_stored_row(identity, timestamp, payload, max_payload_bytes=MAX_PAYLOAD_BYTES):
    """Validate and decode a complete stored row."""
    if not isinstance(payload, str) or len(payload.encode('utf-8')) > max_payload_bytes:
        raise ValueError('Invalid payload')
    event = json.loads(payload)
    validate(event)
    if identity != event['event_id'] or datetime.fromisoformat(timestamp) != datetime.fromisoformat(event['timestamp']):
        raise ValueError('Index disagrees with payload')
    return event


def privacy_check():
    """Inspect a bounded read-only snapshot without pruning or returning contents."""
    unavailable = {'state': 'unavailable', 'checked': None, 'invalid': None}
    if any(path.is_symlink() for path in (ROOT / '.workbench', STATE, DB)):
        return unavailable
    if not DB.exists():
        return {'state': 'empty', 'checked': 0, 'invalid': 0}
    checked = invalid = 0
    try:
        with closing(sqlite3.connect(DB.as_uri() + '?mode=ro', uri=True, timeout=1)) as db:
            db.execute('BEGIN')
            for identity, timestamp, payload in db.execute(
                    'SELECT id, timestamp, payload FROM events LIMIT ?', (PRIVACY_MAX_ROWS + 1,)):
                checked += 1
                if checked > PRIVACY_MAX_ROWS:
                    return unavailable
                try:
                    validate_stored_row(identity, timestamp, payload)
                except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
                    invalid += 1
    except (sqlite3.Error, OSError):
        return unavailable
    return {'state': 'invalid' if invalid else 'valid' if checked else 'empty',
            'checked': checked, 'invalid': invalid}


def list_events():
    if not DB.exists():
        return []
    with closing(connect()) as db, db:
        prune(db)
        events = [json.loads(row[0]) for row in db.execute(
            'SELECT payload FROM events ORDER BY julianday(timestamp), rowid')]
        for event in events:
            validate(event)
        return events


def timeline(events):
    # Local labels make the report readable without disclosing even the pseudonyms.
    labels = defaultdict(dict)
    calls = defaultdict(list)
    rows = []
    for event in events:
        if event['source'] in {'mcp-sample', 'mcp-client', 'skill-demo'}:
            continue
        row = {k: event[k] for k in ('timestamp', 'source', 'event_type', 'tool_name', 'mcp_tool', 'status')}
        for field, label in [('session_id', 'session'), ('task_id', 'turn'), ('correlation_id', 'call')]:
            value = event[field]
            index = labels[label]
            group = (event['source'], event['session_id'], value)
            row[label] = index.setdefault(group, len(index) + 1) if value else None
        if row['call'] and row['session'] and event['event_type'] in TOOL_EVENTS:
            calls[row['call']].append(row)
        rows.append(row)
    counts = dict(paired=0, incomplete=0, ambiguous=0)
    for group in calls.values():
        starts = sum(r['event_type'] == 'PreToolUse' for r in group)
        identity = {(r['turn'], r['tool_name'], r['mcp_tool']) for r in group}
        if len(group) == 1:
            state = 'incomplete'
        elif len(group) == 2 and starts == 1 and len(identity) == 1:
            state = 'paired'
        else:
            state = 'ambiguous'
        counts[state] += 1
        for row in group:
            row['pairing'] = state
    counts['unlinked_events'] = sum(r['event_type'] in TOOL_EVENTS and 'pairing' not in r for r in rows)
    return {'hook_timeline': rows, 'calls': counts}


def hook(adapter="claude"):
    # Explicit opt-in and checkout identity prevent accidental cross-project capture.
    try:
        if os.environ.get('WORKBENCH_OBS_ENABLE') != '1' or Path.cwd().resolve() != ROOT:
            return
        retention_days()
        raw = sys.stdin.buffer.read(65537)
        if len(raw) > 65536:
            return
        payload = json.loads(raw)
        if not isinstance(payload, dict) or ('cwd' in payload and Path(payload['cwd']).resolve() != ROOT):
            return
        event = from_hook(payload, adapter)
        save(correlate(event, payload, correlation_key()))
    except (ValueError, TypeError, OSError, sqlite3.Error, RuntimeError):
        # Never block the underlying agent or echo sensitive hook input.
        return


if __name__ == '__main__':
    adapter = "codex" if len(sys.argv) > 1 and sys.argv[1] == "codex" else "claude"
    hook(adapter)
    if adapter == "codex":
        print("{}")
