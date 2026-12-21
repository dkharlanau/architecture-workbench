"""Synthetic business tools for the local MCP exercise. Never contacts SAP."""
import os
import re
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from mcp.server.fastmcp import Context, FastMCP

import obs_store as store

server = FastMCP(store.MCP_SERVER)


def trace_context(header):
    """Accept only a complete version 00 traceparent. Ignore all other metadata."""
    if isinstance(header, str) and len(header) == 55:
        match = re.fullmatch(r'00-([0-9a-f]{32})-([0-9a-f]{16})-[0-9a-f]{2}', header)
        if match and all(int(value, 16) for value in match.groups()):
            return match.groups()
    return secrets.token_hex(16), None


def record(tool, header, duration_ms, category, outcome=None):
    if os.environ.get('WORKBENCH_OBS_ENABLE') != '1' or Path.cwd().resolve() != store.ROOT:
        return
    store.retention_days()
    trace, parent = trace_context(header)
    key = store.correlation_key()
    event = dict.fromkeys(store.OPTIONAL)
    event.update(event_id=str(uuid.uuid4()), timestamp=datetime.now(timezone.utc).isoformat(),
                 schema_version=2, provenance='synthetic', source='mcp-sample',
                 event_type='McpRequest', mcp_server=store.MCP_SERVER, mcp_tool=tool,
                 trace_id=store.pseudonym(key, 'trace', trace),
                 span_id=store.pseudonym(key, 'span', secrets.token_hex(8)),
                 parent_span_id=store.pseudonym(key, 'span', parent),
                 duration_ms=duration_ms, status='error' if category else 'ok',
                 error_category=category, outcome=outcome)
    store.save(event)


@contextmanager
def measure(ctx, tool):
    start = time.monotonic_ns()
    category = None
    observation = {}
    try:
        yield observation
    except Exception as error:
        category = 'validation' if isinstance(error, ValueError) else 'integration'
        raise
    finally:
        elapsed = (time.monotonic_ns() - start) // 1_000_000
        try:
            header = getattr(ctx.request_context.meta, 'traceparent', None)
            record(tool, header, elapsed, category, observation.get('outcome'))
        except (OSError, ValueError, TypeError, sqlite3.Error, RuntimeError):
            # A telemetry fault must never replace a result or the original tool error.
            pass


@server.tool()
def simulate_sap_idoc_validation(quantity: int, ctx: Context) -> str:
    """Check one synthetic rule for a shipment quantity."""
    with measure(ctx, 'simulate_sap_idoc_validation'):
        if quantity <= 0:
            raise ValueError('Quantity must be positive')
        return 'Quantity accepted'


@server.tool()
def simulate_integration_error(ctx: Context) -> str:
    """Exercise a controlled failure without calling an external service."""
    with measure(ctx, 'simulate_integration_error'):
        raise RuntimeError('Simulated route unavailable')


if __name__ == '__main__':
    server.run(transport='stdio')
