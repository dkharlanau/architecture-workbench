"""Deterministic checks of restricted synthetic diagnostic fixtures."""
from collections import Counter
from decimal import Decimal
import re

VOCAB = {
    'cause': {'missing_segment', 'invalid_quantity', 'route_unavailable'},
    'severity': {'low', 'medium', 'high'},
    'action': {'request_correction', 'retry_later', 'investigate'},
}


def label(value):
    return isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,40}', value) is not None


def diagnosis(value, *, expected):
    if value is None and not expected:
        return {key: None for key in VOCAB}
    if not isinstance(value, dict) or set(value) != set(VOCAB):
        raise ValueError('Diagnosis must contain the three permitted fields')
    for key, allowed in VOCAB.items():
        if value[key] is None and not expected:
            continue
        if not isinstance(value[key], str) or value[key] not in allowed:
            raise ValueError('Unsupported diagnosis value')
    return value


def evaluate(document):
    if (not isinstance(document, dict) or set(document) != {'synthetic', 'version', 'cases', 'workflows'}
            or document['synthetic'] is not True or not label(document['version'])
            or not isinstance(document['cases'], list) or not document['cases']
            or not isinstance(document['workflows'], dict) or not document['workflows']):
        raise ValueError('Expected a versioned synthetic evaluation fixture')
    cases = {}
    for row in document['cases']:
        if (not isinstance(row, dict) or set(row) != {'id', 'expected'}
                or not label(row['id']) or row['id'] in cases):
            raise ValueError('Case IDs must be distinct labels')
        cases[row['id']] = diagnosis(row['expected'], expected=True)
    results = {}
    for name, entries in document['workflows'].items():
        if not label(name) or not isinstance(entries, list):
            raise ValueError('Workflow must have a label and a list of results')
        received = {}
        for row in entries:
            if (not isinstance(row, dict) or set(row) != {'case', 'execution', 'diagnosis'}
                    or not isinstance(row['case'], str) or row['case'] not in cases or row['case'] in received
                    or row['execution'] not in ('completed', 'error', 'unknown')):
                raise ValueError('Invalid or repeated workflow result')
            received[row['case']] = (row['execution'], diagnosis(row['diagnosis'], expected=False))
        checks_total = Counter()
        execution = Counter()
        rows = []
        for key, expected in cases.items():
            state, actual = received.get(key, ('unknown', diagnosis(None, expected=False)))
            execution[state] += 1
            checks = {field: 'unknown' if actual[field] is None else
                      'match' if actual[field] == value else 'mismatch'
                      for field, value in expected.items()}
            checks_total.update(checks.values())
            verdict = 'fail' if 'mismatch' in checks.values() else 'unknown' if 'unknown' in checks.values() else 'pass'
            rows.append({'case': key, 'execution': state, 'checks': checks, 'verdict': verdict})
        matched, wrong, missing = (checks_total[key] for key in ('match', 'mismatch', 'unknown'))
        score = None if missing else format((Decimal(matched) / Decimal(matched + wrong)).quantize(Decimal('0.0001')).normalize(), 'f')
        results[name] = {'cases': rows, 'execution': {key: execution[key] for key in ('completed', 'error', 'unknown')},
                         'matched': matched, 'mismatched': wrong, 'missing': missing, 'score': score}
    return {'synthetic': True, 'version': document['version'], 'workflows': results,
            'note': 'Exact checks against fixture labels. No model, human review or user outcome was measured.'}
