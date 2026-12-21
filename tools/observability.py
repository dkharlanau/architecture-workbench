"""Offline synthetic observability slice. No agent hooks or network export."""
import json
import os
import sqlite3
from contextlib import closing
import tempfile
import uuid
from datetime import datetime

TYPES = {'task', 'model', 'tool'}
STATUSES = {'ok', 'error'}
FIELDS = {'event_id', 'timestamp', 'event_type', 'source', 'schema_version',
          'trace_id', 'span_id', 'parent_span_id', 'status', 'duration_ms',
          'input_tokens', 'output_tokens', 'provenance'}


def validate(event):
    if set(event) != FIELDS:
        raise ValueError('Event fields must match the metadata allowlist')
    for key in ('event_id', 'trace_id', 'span_id'):
        uuid.UUID(event[key])
    if event['parent_span_id'] is not None:
        uuid.UUID(event['parent_span_id'])
    dt = datetime.fromisoformat(event['timestamp'])
    if dt.utcoffset() is None:
        raise ValueError('Timestamp must include a timezone')
    if event['event_type'] not in TYPES or event['status'] not in STATUSES:
        raise ValueError('Invalid event type or status')
    if event['source'] != 'offline-demo' or event['provenance'] != 'synthetic' or event['schema_version'] != 1:
        raise ValueError('Only schema v1 synthetic demo events are supported')
    for key in ('duration_ms', 'input_tokens', 'output_tokens'):
        value = event[key]
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError('Measurements must be nonnegative integers or null')
    if len(json.dumps(event)) > 4096:
        raise ValueError('Event too large')


def store(connection, event):
    validate(event)
    connection.execute('CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
    payload = json.dumps(event, sort_keys=True)
    result = connection.execute('INSERT OR IGNORE INTO events VALUES (?, ?)',
                                (event['event_id'], payload))
    existing = (connection.execute('SELECT payload FROM events WHERE id = ?', (event['event_id'],)).fetchone()
                if not result.rowcount else None)
    connection.commit()
    if existing is not None and existing[0] != payload:
        raise ValueError('Conflicting duplicate event ID')
    return result.rowcount == 1


def demo():
    import obs_agent
    message = {'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'up'}
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, 'demo.db')
        with closing(sqlite3.connect(path)) as db, db:
            workflow = obs_agent.execute(message, obs_agent.MockProvider(), writer=lambda event: store(db, event))
            if workflow['recording_failures']:
                raise ValueError('Synthetic event storage failed')
            duplicate_inserted = store(db, workflow['events'][0])
            try:
                store(db, dict(workflow['events'][0], status='error'))
            except ValueError as error:
                if str(error) != 'Conflicting duplicate event ID':
                    raise
                conflicting_duplicate_rejected = True
            else:
                conflicting_duplicate_rejected = False
        with closing(sqlite3.connect(path)) as db, db:
            saved = [json.loads(row[0]) for row in db.execute('SELECT payload FROM events ORDER BY rowid')]
    by_id = {event['event_id']: event for event in saved}
    events = [by_id[event['event_id']] for event in workflow['events']]
    retry = obs_agent.execute(message, obs_agent.MockProvider(timeouts=1))
    def broken_writer(_event):
        raise sqlite3.OperationalError('Synthetic storage failure')
    degraded = obs_agent.execute(message, obs_agent.MockProvider(), writer=broken_writer)
    return {'correlation_id': events[0]['trace_id'], 'synthetic': True, 'created': len(events),
            'stored_and_reopened': len(saved), 'duplicate_inserted': duplicate_inserted,
            'conflicting_duplicate_rejected': conflicting_duplicate_rejected,
            'export': 'disabled for this demo', 'backend_ingestion': 'not verified', 'events': events,
            'workflow': {'diagnosis': workflow['diagnosis'], 'usage': workflow['usage'],
                         'usage_provenance': workflow['usage_provenance'],
                         'usage_scope': workflow['usage_scope'], 'total_usage': workflow['total_usage'],
                         'steps': workflow['steps'],
                         'tool_calls': sum(event['event_type'] == 'tool' for event in events),
                         'model_attempts': workflow['attempts']},
            'retry_drill': {'attempts': retry['attempts'],
                            'model_statuses': [event['status'] for event in retry['events']
                                               if event['event_type'] == 'model'],
                            'diagnosis_unchanged': retry['diagnosis'] == workflow['diagnosis'],
                            'successful_attempt_usage': retry['usage'], 'total_usage': retry['total_usage']},
            'telemetry_failure_drill': {'recording_failures': degraded['recording_failures'],
                                        'diagnosis_unchanged': degraded['diagnosis'] == workflow['diagnosis']}}


def doctor(probe_versions=False):
    import obs_doctor
    return obs_doctor.report(probe_versions=probe_versions)
