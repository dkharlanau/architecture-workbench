"""Create an explicit, aggregate-only snapshot for the local workshop."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from math import ceil
import os
from pathlib import Path
import tempfile

import obs_export
import obs_coverage
import obs_skills
import obs_store


def snapshot():
    """Validate the complete local snapshot before deriving bounded aggregates."""
    events = obs_export.snapshot()
    hooks = [event for event in events if event['source'] in {'codex-hook', 'claude-hook'}]
    session_keys = {(event['source'], event['session_id']) for event in hooks if event['session_id']}
    durations = defaultdict(list)
    errors = defaultdict(Counter)
    clients = defaultdict(Counter)
    for event in events:
        if event['source'] == 'mcp-sample':
            tool = event['mcp_tool']
            durations[tool].append(event['duration_ms'])
            if event['status'] == 'error':
                errors[tool][event['error_category']] += 1
        elif event['source'] == 'mcp-client':
            client = clients[event['mcp_tool']]
            client['attempts'] += 1
            client['timeouts'] += int(event['error_category'] == 'timeout')
            client['tool_errors'] += int(event['error_category'] == 'tool')
            client['retries'] += event['retry_count']
    server = {}
    for tool, samples in sorted(durations.items()):
        samples.sort()
        server[tool] = {'requests': len(samples), 'errors': sum(errors[tool].values()),
                        'failure_categories': dict(sorted(errors[tool].items())),
                        'p50_ms': samples[ceil(len(samples) * .5) - 1],
                        'p95_ms': samples[ceil(len(samples) * .95) - 1]}
    skill_rows = [event for event in events if event['source'] == 'skill-demo']
    skill_stats = None
    if skill_rows:
        skill_stats = {version: {key: value for key, value in values.items() if key != 'durations_ms'}
                       for version, values in obs_skills.analyze(skill_rows).items()}
    return {'generated_at': datetime.now(timezone.utc).isoformat(),
            'retention_days': obs_store.retention_days(), 'events': len(events),
            'sources': dict(sorted(Counter(event['source'] for event in events).items())),
            'observed_session_keys': len(session_keys),
            'missing_hook_session_ids': sum(event['session_id'] is None for event in hooks),
            'hook_calls': obs_store.timeline(events)['calls'],
            'mcp_server': server, 'mcp_clients': {name: dict(values) for name, values in sorted(clients.items())},
            'skills': skill_stats, 'coverage': obs_coverage.analyze(events), 'backend_verified': None}


def publish(source):
    """Atomically replace only the named generated page, never follow an output symlink."""
    folder = obs_store.ROOT / '.workbench'
    if folder.is_symlink():
        raise ValueError('Dashboard output is unavailable')
    folder.mkdir(mode=0o700, exist_ok=True)
    destination = folder / 'observability-local.html'
    if destination.is_symlink() or (destination.exists() and not destination.is_file()):
        raise ValueError('Dashboard output is unavailable')
    pending = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=folder, delete=False) as output:
            pending = Path(output.name)
            output.write(source.read_text(encoding='utf-8'))
        os.replace(pending, destination)
        return destination
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)
