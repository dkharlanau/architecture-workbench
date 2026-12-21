"""Trace a fictional diagnosis from fixture reading through evaluation."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile

import obs_agent
import obs_diagnosis
import obs_eval
import observability

LAB = Path(__file__).resolve().parent.parent / 'labs/ai-observability'


def fixtures():
    inputs = json.loads((LAB / 'diagnosis-inputs.json').read_text(encoding='utf-8'))
    reference = json.loads((LAB / 'evaluation-fixture.json').read_text(encoding='utf-8'))
    if (not isinstance(inputs, dict) or not isinstance(reference, dict)
            or inputs.get('synthetic') is not True or reference.get('synthetic') is not True
            or not obs_eval.label(inputs.get('version')) or not obs_eval.label(reference.get('version'))
            or not isinstance(inputs.get('cases'), list) or not isinstance(reference.get('cases'), list)):
        raise ValueError('Invalid synthetic fixtures')
    cases = [row for row in inputs['cases'] if isinstance(row, dict) and row.get('id') == 'C2']
    expected = [row for row in reference['cases'] if isinstance(row, dict) and row.get('id') == 'C2']
    if len(cases) != 1 or len(expected) != 1 or set(cases[0]) != {'id', 'message'} or set(expected[0]) != {'id', 'expected'}:
        raise ValueError('Invalid synthetic case')
    return inputs['version'], reference['version'], cases[0]['message'], expected[0]


def workflow(provider, *, writer=None):
    recorder = obs_agent.Recorder(writer)
    steps = []
    with recorder.span('task') as task:
        with recorder.span('tool', task['span_id']):
            input_version, evaluation_version, message, expected = fixtures()
        steps.append('read_fixtures')
        with recorder.span('tool', task['span_id']):
            obs_diagnosis.validate_message(message)
        steps.append('validate')
        with recorder.span('tool', task['span_id']):
            rule = obs_diagnosis.select_rule(message)
        steps.append('select_rule')
        with recorder.span('model', task['span_id']) as span:
            diagnosis, usage = obs_agent.checked_response(provider.generate(rule))
            if usage is not None:
                span.update(input_tokens=usage['input_tokens'], output_tokens=usage['output_tokens'])
        steps.append('mock_generation' if isinstance(provider, obs_agent.MockProvider) else 'provider_generation')
        with recorder.span('tool', task['span_id']):
            evaluation = obs_eval.evaluate({'synthetic': True, 'version': evaluation_version, 'cases': [expected],
                                            'workflows': {'candidate': [{'case': 'C2', 'execution': 'completed',
                                                                         'diagnosis': diagnosis}]}})
        steps.append('evaluate')
    return {'synthetic': True, 'input_version': input_version, 'evaluation_version': evaluation_version,
            'steps': steps, 'diagnosis': diagnosis, 'evaluation_verdict': evaluation['workflows']['candidate']['cases'][0]['verdict'],
            'usage': usage, 'usage_provenance': ('unknown' if usage is None else
                                                 'synthetic mock report' if isinstance(provider, obs_agent.MockProvider)
                                                 else 'supplied provider report'),
            'events': recorder.events, 'recording_failures': recorder.failures}


def demo():
    with tempfile.TemporaryDirectory(prefix='workbench-diagnosis-') as directory:
        path = Path(directory) / 'events.sqlite3'
        with closing(sqlite3.connect(path)) as db:
            result = workflow(obs_agent.MockProvider(), writer=lambda event: observability.store(db, event))
            if result['recording_failures']:
                raise ValueError('Could not store synthetic trace')
        with closing(sqlite3.connect(path)) as db:
            saved = [json.loads(row[0]) for row in db.execute('SELECT payload FROM events ORDER BY rowid')]
        by_id = {event['event_id']: event for event in saved}
        result['events'] = [by_id[event['event_id']] for event in result['events']]
        result['stored_and_reopened'] = len(saved)
    result['note'] = ('Synthetic local functions, mock provider and exact fixture checks. '
                      'No SAP system, real model, human review or business outcome was measured.')
    return result
