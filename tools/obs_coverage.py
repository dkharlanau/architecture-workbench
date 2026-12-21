"""Aggregate correlation coverage of validated local observations."""
from collections import Counter, defaultdict

import obs_export
import obs_store


def ratio(numerator, denominator):
    return {'numerator': numerator, 'denominator': denominator,
            'fraction': numerator / denominator if denominator else None}


def analyze(events):
    for event in events:
        obs_store.validate(event)
    hook_events = [event for event in events
                   if event['source'] in {'codex-hook', 'claude-hook'}
                   and event['event_type'] in obs_store.TOOL_EVENTS]
    hooks = {'tool_events': len(hook_events),
             'session_identity': ratio(sum(event['session_id'] is not None for event in hook_events), len(hook_events)),
             'call_identity': ratio(sum(event['session_id'] is not None and event['correlation_id'] is not None
                                        for event in hook_events), len(hook_events)),
             'calls': obs_store.timeline(events)['calls']}
    traces = defaultdict(list)
    for event in events:
        if event['source'] in {'mcp-client', 'mcp-sample'}:
            traces[event['trace_id']].append(event)
    states = Counter({name: 0 for name in ('resolved', 'missing_parent', 'unobserved_parent', 'conflict', 'ambiguous')})
    client_count = server_count = without_server = fully_linked = 0
    for rows in traces.values():
        by_span = defaultdict(list)
        for event in rows:
            by_span[event['span_id']].append(event)
        clients = [event for event in rows if event['source'] == 'mcp-client']
        servers = [event for event in rows if event['source'] == 'mcp-sample']
        client_count += len(clients)
        server_count += len(servers)
        resolved = set()
        trace_states = []
        for server in servers:
            parent = server['parent_span_id']
            candidates = by_span.get(parent, []) if parent else []
            if len(by_span[server['span_id']]) != 1 or len(candidates) > 1:
                state = 'ambiguous'
            elif parent is None:
                state = 'missing_parent'
            elif not candidates:
                state = 'unobserved_parent'
            elif candidates[0]['source'] != 'mcp-client' or candidates[0]['mcp_tool'] != server['mcp_tool']:
                state = 'conflict'
            else:
                state = 'resolved'
                resolved.add(parent)
            states[state] += 1
            trace_states.append(state)
        unresolved_clients = sum(client['span_id'] not in resolved or len(by_span[client['span_id']]) != 1
                                 for client in clients)
        without_server += unresolved_clients
        if clients and servers and not unresolved_clients and all(state == 'resolved' for state in trace_states):
            fully_linked += 1
    mcp = {'traces': len(traces), 'client_attempts': client_count, 'server_spans': server_count,
           'server_parent_states': dict(states),
           'resolved_server_parents': ratio(states['resolved'], server_count),
           'clients_without_resolved_server': without_server,
           'fully_linked_observed_traces': fully_linked}
    return {'events': len(events), 'retention_days': obs_store.retention_days(),
            'hooks': hooks, 'mcp': mcp, 'expected_operations': None,
            'note': ('Ratios cover recorded observations only. Unobserved operations and complete trace coverage are unknown; '
                     'client and server observations are separate views.')}


def report():
    return analyze(obs_export.snapshot())
