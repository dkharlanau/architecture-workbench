"""Display local MCP spans using report-local labels."""
from collections import Counter, defaultdict
from datetime import datetime
import hashlib


def groups(events):
    traces = defaultdict(list)
    for event in events:
        if event.get('trace_id') and event.get('span_id'):
            traces[event['trace_id']].append(event)
    # Order traces by the earliest recorded timestamp.
    return sorted(traces.values(), key=lambda rows: min(datetime.fromisoformat(e['timestamp']) for e in rows))


def token(rows):
    return hashlib.sha256(('workbench-trace:' + rows[0]['trace_id']).encode()).hexdigest()[:16]


def listing(traces):
    return [{'trace': token(rows), 'spans': len(rows)} for rows in traces]


def select(traces, value):
    matches = [rows for rows in traces if token(rows) == value]
    if len(matches) != 1:
        raise ValueError('Trace selection is ambiguous' if matches else 'Trace selection is unavailable')
    return matches[0]


def view(events):
    ordered = sorted(events, key=lambda e: datetime.fromisoformat(e['timestamp']))
    counts = Counter(e['span_id'] for e in ordered)
    labels = {id(e): f"span-{i}" for i, e in enumerate(ordered, 1)}
    by_id = {e['span_id']: e for e in ordered if counts[e['span_id']] == 1}
    parents = {}
    reasons = {}
    for e in ordered:
        item = id(e)
        parent = e.get('parent_span_id')
        if counts[e['span_id']] != 1:
            reasons[item] = 'duplicate span ID'
        elif parent and counts[parent] != 1:
            reasons[item] = 'missing parent' if not counts[parent] else 'ambiguous parent'
        elif parent:
            parents[item] = id(by_id[parent])
    # Break every edge participating in a cycle. Descendants remain attached.
    for item in list(parents):
        path, current = [], item
        while current in parents and current not in path:
            path.append(current)
            current = parents[current]
        if current in path:
            for cycle in path[path.index(current):]:
                reasons[cycle] = 'cyclic parent'
                parents.pop(cycle, None)
    rows = []
    for e in ordered:
        item = id(e)
        rows.append({'span': labels[item], 'parent': labels.get(parents.get(item)),
                     'relationship': reasons.get(item, 'linked' if item in parents else 'root'),
                     'timestamp': e['timestamp'], 'source': e['source'],
                     'tool': e.get('mcp_tool') or 'unknown',
                     'attempt': e['retry_count'] + 1 if e.get('retry_count') is not None else 'unknown',
                     'status': e.get('status') or 'unknown',
                     'error': e.get('error_category') or 'unknown',
                     'outcome': e.get('outcome') or 'unknown',
                     'duration_ms': e['duration_ms'] if e.get('duration_ms') is not None else 'unknown'})
    nodes = {row['span']: {'span': row['span'], 'relationship': row['relationship'], 'children': []} for row in rows}
    tree = []
    for row in rows:
        target = nodes[row['parent']]['children'] if row['parent'] else tree
        target.append(nodes[row['span']])
    return {'timeline': rows, 'tree': tree,
            'note': 'Parent labels describe recorded links. Trace tokens are linkable within this store.'}
