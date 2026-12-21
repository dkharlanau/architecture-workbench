"""Explicit local export of one validated, read-only event-store snapshot."""
from contextlib import closing
import csv
from datetime import datetime, timedelta, timezone
import io
import json
import sqlite3

import obs_store

MAX_ROWS = obs_store.MAX_SNAPSHOT_ROWS
MAX_PAYLOAD_BYTES = obs_store.MAX_PAYLOAD_BYTES


def snapshot():
    """Validate all rows, including expired rows, before returning active events."""
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(days=obs_store.retention_days())
        path = obs_store.DB
        if any(p.is_symlink() for p in (obs_store.ROOT / '.workbench', obs_store.STATE, path)):
            raise ValueError('Symlinked store')
        if not path.exists():
            return []
        events = []
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=1)) as db:
            db.execute('BEGIN')
            rows = db.execute('SELECT id, timestamp, payload FROM events ORDER BY rowid LIMIT ?',
                              (MAX_ROWS + 1,)).fetchall()
            if len(rows) > MAX_ROWS:
                raise ValueError('Store exceeds export limit')
            for identity, timestamp, payload in rows:
                event = obs_store.validate_stored_row(identity, timestamp, payload, MAX_PAYLOAD_BYTES)
                recorded = datetime.fromisoformat(event['timestamp'])
                if recorded >= cutoff:
                    events.append(event)
        return sorted(events, key=lambda event: datetime.fromisoformat(event['timestamp']))
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RuntimeError, RecursionError, OSError, sqlite3.Error):
        raise ValueError('Export unavailable: store or retention validation failed') from None


def render(kind):
    if kind not in {'json', 'csv'}:
        raise ValueError('Unsupported export format')
    events = snapshot()
    if kind == 'json':
        return json.dumps({'schema_version': 2, 'events': events}, indent=2) + '\n'
    output = io.StringIO(newline='')
    fields = list(obs_store.REQUIRED) + obs_store.OPTIONAL
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator='\n')
    writer.writeheader()
    writer.writerows(events)
    return output.getvalue()
