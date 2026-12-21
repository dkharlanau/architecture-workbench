"""Synthetic self-assessment: declared states are not independent evidence."""
import json
from pathlib import Path

CHECKS = (
    ('opt_in', 'Opt-in collection', 'Owner-approved scope and a disabled-by-default test.',
     'Verify the opt-in and disabled paths with synthetic data.'),
    ('privacy', 'Metadata and privacy', 'Allowlist, payload inspection and an owner-approved data policy.',
     'Inspect synthetic payloads, retention and access boundaries.'),
    ('retention', 'Retention and cleanup', 'A configured policy and evidence of cleanup under normal and failure conditions.',
     'Test expiry, idle cleanup and invalid records in a disposable store.'),
    ('correlation', 'Correlation and coverage', 'Scoped identities and an independently defined expected operation set.',
     'Test matching, duplicates, missing identities and the coverage denominator.'),
    ('export', 'Export execution', 'A known synthetic event and evidence of the selected exporter attempt.',
     'Emit a synthetic event and observe the exporter result separately from ingestion.'),
    ('backend_query', 'Backend ingestion', 'A query that finds the expected synthetic trace at the intended backend.',
     'Query the intended backend for the known trace and record the result.'),
    ('recovery', 'Failure and recovery', 'Observed failures, business continuity and recovery checks for the chosen architecture.',
     'Inject an outage and verify business behavior, loss and recovery independently.'),
    ('evaluation', 'Outcome and quality', 'A versioned cohort, outcomes and evaluated cases with independent expected results.',
     'Define task success and evaluate a versioned synthetic case set.'),
    ('baseline', 'Business baseline', 'Comparable human and AI-assisted samples, quality criteria and cost assumptions.',
     'Agree on a baseline and collect authorized comparable observations.'),
)
MAX_BYTES = 32768


def assess(document):
    keys = {row[0] for row in CHECKS}
    if (not isinstance(document, dict) or set(document) != {'synthetic', 'schema_version', 'responses'}
            or document['synthetic'] is not True or type(document['schema_version']) is not int
            or document['schema_version'] != 1 or not isinstance(document['responses'], dict)
            or not set(document['responses']).issubset(keys)
            or any(value not in ('met', 'gap', 'unknown') for value in document['responses'].values())):
        raise ValueError('Invalid synthetic assessment')
    rows = []
    for identity, title, evidence, next_check in CHECKS:
        state = document['responses'].get(identity, 'unknown')
        rows.append({'id': identity, 'title': title, 'reported': state,
                     'required_evidence': evidence, 'next_check': next_check})
    return {'synthetic': True, 'verification': 'not independently verified', 'checks': rows,
            'summary': {'reported_met': sum(row['reported'] == 'met' for row in rows),
                        'reported_gap': sum(row['reported'] == 'gap' for row in rows),
                        'unknown': sum(row['reported'] == 'unknown' for row in rows)},
            'note': 'Fixture claims are not verification, a maturity score or an assessment of any real organization.'}


def load(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate field')
            result[key] = value
        return result
    with Path(path).open('rb') as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('Assessment too large')
    return assess(json.loads(raw.decode('utf-8'), object_pairs_hook=unique))
