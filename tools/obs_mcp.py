"""Optional read-only MCP server with bounded, sanitized local summaries."""
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone, timedelta
import json
from math import ceil
import re
import sqlite3

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field
import obs_store
import obs_traces

server = FastMCP('workbench-observability')
MAX_EVENTS = 5000
MAX_TRACES = 100
MAX_SPANS = 256


class ToolStats(BaseModel):
    requests: int
    errors: int
    failure_categories: dict[str, int]
    p50_ms: int
    p95_ms: int


class ClientStats(BaseModel):
    attempts: int
    retries: int
    timeouts: int
    tool_errors: int


class Health(BaseModel):
    state: str
    events: int | None
    backend_verified: bool = False
    sources: dict[str, int] = Field(default_factory=dict)
    sample_tools: dict[str, ToolStats] = Field(default_factory=dict)
    clients: dict[str, ClientStats] = Field(default_factory=dict)
    provenance: str = 'local hooks and synthetic MCP and skill events'
    note: str = ''


class TraceSummary(BaseModel):
    trace: str = Field(description='Linkable, local trace selection token')
    spans: int


class TraceList(BaseModel):
    state: str
    traces: list[TraceSummary] = Field(default_factory=list)
    note: str = 'Local synthetic MCP spans only; trace tokens are linkable within this store.'


class TraceRow(BaseModel):
    span: str
    parent: str | None
    relationship: str
    timestamp: str
    source: str
    tool: str
    attempt: int | str
    status: str
    error: str
    outcome: str
    duration_ms: int | str


class TraceDetail(BaseModel):
    state: str
    timeline: list[TraceRow] = Field(default_factory=list)
    note: str = 'Recorded local synthetic MCP relationships only; missing data is unknown.'


class RunToolStats(ToolStats):
    error_rate: float


class RunMetrics(BaseModel):
    server: dict[str, RunToolStats] = Field(default_factory=dict)
    clients: dict[str, ClientStats] = Field(default_factory=dict)


class ToolDelta(BaseModel):
    requests: int
    errors: int
    error_rate: float | None
    p50_ms: int | None
    p95_ms: int | None


class RunDelta(BaseModel):
    server: dict[str, ToolDelta] = Field(default_factory=dict)
    clients: dict[str, ClientStats] = Field(default_factory=dict)


class RunComparison(BaseModel):
    state: str
    before: RunMetrics | None = None
    after: RunMetrics | None = None
    delta: RunDelta | None = None
    note: str = ('Observed synthetic spans only. Client attempts and server requests are separate; '
                 'missing observations do not prove missing activity.')


class CoverageRatio(BaseModel):
    numerator: int
    denominator: int
    fraction: float | None


class CoverageCalls(BaseModel):
    paired: int
    incomplete: int
    ambiguous: int
    unlinked_events: int


class HookCoverage(BaseModel):
    tool_events: int
    session_identity: CoverageRatio
    call_identity: CoverageRatio
    calls: CoverageCalls


class ParentStates(BaseModel):
    resolved: int
    missing_parent: int
    unobserved_parent: int
    conflict: int
    ambiguous: int


class McpCoverage(BaseModel):
    traces: int
    client_attempts: int
    server_spans: int
    server_parent_states: ParentStates
    resolved_server_parents: CoverageRatio
    clients_without_resolved_server: int
    fully_linked_observed_traces: int


class CoverageData(BaseModel):
    events: int
    retention_days: int
    hooks: HookCoverage
    mcp: McpCoverage
    expected_operations: None = None
    note: str


class CoverageResponse(BaseModel):
    state: str
    coverage: CoverageData | None = None


def _read_trace_groups():
    """Validate active rows in a read-only snapshot before returning any trace."""
    path = obs_store.DB
    if any(p.is_symlink() for p in (obs_store.ROOT / '.workbench', obs_store.STATE, path)):
        return 'unavailable', []
    if not path.exists():
        return 'empty', []
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(days=obs_store.retention_days())
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=1)) as db:
            rows = db.execute('SELECT id, timestamp, payload FROM events '
                              'WHERE julianday(timestamp) >= julianday(?) '
                              'ORDER BY julianday(timestamp), rowid LIMIT ?',
                              (cutoff.isoformat(), MAX_EVENTS + 1)).fetchall()
        if len(rows) > MAX_EVENTS:
            return 'limit_exceeded', []
        events = []
        for identity, timestamp, payload in rows:
            event = json.loads(payload)
            obs_store.validate(event)
            stored_at = datetime.fromisoformat(event['timestamp'])
            if identity != event['event_id'] or datetime.fromisoformat(timestamp) != stored_at:
                return 'unavailable', []
            if stored_at < cutoff:
                continue
            if event['source'] in {'mcp-client', 'mcp-sample'}:
                events.append(event)
        traces = obs_traces.groups(events)
        return ('available' if traces else 'empty'), traces
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RuntimeError, OSError, sqlite3.Error):
        return 'unavailable', []


@server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
def list_traces() -> TraceList:
    """List bounded local synthetic MCP traces without returning stored IDs."""
    state, groups = _read_trace_groups()
    if len(groups) > MAX_TRACES:
        return TraceList(state='limit_exceeded')
    return TraceList(state=state, traces=obs_traces.listing(groups))


@server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
def get_trace(trace: str) -> TraceDetail:
    """Show sanitized span relationships for one token from list_traces."""
    if not re.fullmatch(r'[0-9a-f]{16}', trace):
        return TraceDetail(state='invalid_token')
    state, groups = _read_trace_groups()
    if state not in {'available', 'empty'}:
        return TraceDetail(state=state)
    matches = [rows for rows in groups if obs_traces.token(rows) == trace]
    if len(matches) != 1:
        return TraceDetail(state='ambiguous' if matches else 'not_found')
    if len(matches[0]) > MAX_SPANS:
        return TraceDetail(state='limit_exceeded')
    return TraceDetail(state='available', timeline=obs_traces.view(matches[0])['timeline'])


def _run_metrics(events):
    durations = defaultdict(list)
    failures = defaultdict(Counter)
    clients = defaultdict(Counter)
    for event in events:
        tool = event['mcp_tool']
        if event['source'] == 'mcp-sample':
            durations[tool].append(event['duration_ms'])
            if event['status'] == 'error':
                failures[tool][event['error_category']] += 1
        elif event['source'] == 'mcp-client':
            clients[tool]['attempts'] += 1
            clients[tool]['retries'] += event['retry_count']
            clients[tool]['timeouts'] += int(event['error_category'] == 'timeout')
            clients[tool]['tool_errors'] += int(event['error_category'] == 'tool')
    server = {}
    for tool, samples in durations.items():
        samples.sort()
        errors = sum(failures[tool].values())
        server[tool] = RunToolStats(requests=len(samples), errors=errors, error_rate=errors / len(samples),
                                    failure_categories=dict(failures[tool]),
                                    p50_ms=samples[ceil(len(samples) * .5) - 1],
                                    p95_ms=samples[ceil(len(samples) * .95) - 1])
    return RunMetrics(server=server, clients={name: ClientStats(**values) for name, values in clients.items()})


@server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
def compare_runs(before: str, after: str) -> RunComparison:
    """Compare two local synthetic MCP trace tokens; deltas are after minus before."""
    if not all(re.fullmatch(r'[0-9a-f]{16}', token) for token in (before, after)):
        return RunComparison(state='invalid_token')
    state, groups = _read_trace_groups()
    if state not in {'available', 'empty'}:
        return RunComparison(state=state)
    selected = []
    for token in (before, after):
        matches = [rows for rows in groups if obs_traces.token(rows) == token]
        if len(matches) != 1:
            return RunComparison(state='ambiguous' if matches else 'not_found')
        rows = matches[0]
        if len(rows) > MAX_SPANS:
            return RunComparison(state='limit_exceeded')
        if len({event['span_id'] for event in rows}) != len(rows):
            return RunComparison(state='ambiguous')
        selected.append(_run_metrics(rows))
    left, right = selected
    server = {}
    for tool in sorted(set(left.server) | set(right.server)):
        first, second = left.server.get(tool), right.server.get(tool)
        server[tool] = ToolDelta(requests=(second.requests if second else 0) - (first.requests if first else 0),
                                 errors=(second.errors if second else 0) - (first.errors if first else 0),
                                 error_rate=second.error_rate - first.error_rate if first and second else None,
                                 p50_ms=second.p50_ms - first.p50_ms if first and second else None,
                                 p95_ms=second.p95_ms - first.p95_ms if first and second else None)
    clients = {}
    for tool in sorted(set(left.clients) | set(right.clients)):
        first, second = left.clients.get(tool), right.clients.get(tool)
        clients[tool] = ClientStats(**{key: (getattr(second, key) if second else 0)
                                            - (getattr(first, key) if first else 0)
                                       for key in ('attempts', 'retries', 'timeouts', 'tool_errors')})
    return RunComparison(state='available', before=left, after=right, delta=RunDelta(server=server, clients=clients))


@server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
def inspect_telemetry_coverage() -> CoverageResponse:
    """Summarize observed local correlation without exposing identifiers or payloads."""
    try:
        import obs_coverage
        coverage = obs_coverage.report()
    except (ValueError, OSError):
        return CoverageResponse(state='unavailable')
    return CoverageResponse(state='available' if coverage['events'] else 'empty', coverage=coverage)


@server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
def observability_health() -> Health:
    """Summarize unexpired events without returning payloads, identifiers or arguments."""
    path = obs_store.DB
    if any(p.is_symlink() for p in (obs_store.ROOT / '.workbench', obs_store.STATE, path)):
        return Health(state='unavailable', events=None)
    if not path.exists():
        return Health(state='empty', events=0)
    counts = Counter()
    durations = defaultdict(list)
    failures = defaultdict(Counter)
    clients = defaultdict(Counter)
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(days=obs_store.retention_days())
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=1)) as db:
            rows = db.execute('SELECT payload FROM events WHERE julianday(timestamp) >= julianday(?)',
                              (cutoff.isoformat(),))
            for (payload,) in rows:
                event = json.loads(payload)
                obs_store.validate(event)
                counts[event['source']] += 1
                if event['source'] == 'mcp-sample':
                    tool = event['mcp_tool']
                    durations[tool].append(event['duration_ms'])
                    if event['status'] == 'error':
                        failures[tool][event['error_category']] += 1
                elif event['source'] == 'mcp-client':
                    row = clients[event['mcp_tool']]
                    row['attempts'] += 1
                    row['retries'] += event['retry_count']
                    row['timeouts'] += int(event['error_category'] == 'timeout')
                    row['tool_errors'] += int(event['error_category'] == 'tool')
    except (ValueError, TypeError, AttributeError, RuntimeError, sqlite3.Error):
        return Health(state='unavailable', events=None)
    stats = {}
    for tool, samples in durations.items():
        samples.sort()
        n = len(samples)
        stats[tool] = ToolStats(requests=n, errors=sum(failures[tool].values()),
                                failure_categories=dict(failures[tool]),
                                p50_ms=samples[ceil(n * .5) - 1], p95_ms=samples[ceil(n * .95) - 1])
    return Health(state='available', events=sum(counts.values()), sources=dict(counts), sample_tools=stats,
                  clients={name: ClientStats(**values) for name, values in clients.items()},
                  note='Read-only summary. Expired rows are hidden. Only server requests count toward latency.')


if __name__ == '__main__':
    server.run(transport='stdio')
