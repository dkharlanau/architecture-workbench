"""Rules-based diagnosis of fictional integration messages. No SAP system is called."""
import json
from contextlib import nullcontext
from pathlib import Path

import obs_eval

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'labs/ai-observability'
RULES = {
    'missing_segment': {'cause': 'missing_segment', 'severity': 'high', 'action': 'request_correction'},
    'invalid_quantity': {'cause': 'invalid_quantity', 'severity': 'high', 'action': 'request_correction'},
    'route_unavailable': {'cause': 'route_unavailable', 'severity': 'medium', 'action': 'retry_later'},
}


def validate_message(message):
    if not isinstance(message, dict) or set(message) != {'segments', 'quantity', 'route'}:
        raise ValueError('Invalid synthetic message')
    segments = message['segments']
    if (not isinstance(segments, list) or any(not isinstance(s, str) or s not in ('HEADER', 'ITEM') for s in segments)
            or len(set(segments)) != len(segments) or type(message['quantity']) is not int
            or message['route'] not in ('up', 'down')):
        raise ValueError('Invalid synthetic message')


def select_rule(message):
    if set(message['segments']) != {'HEADER', 'ITEM'}:
        return 'missing_segment'
    if message['quantity'] <= 0:
        return 'invalid_quantity'
    if message['route'] == 'down':
        return 'route_unavailable'
    return None


def inspect(message, tracer=None):
    steps = []
    def span(name):
        return tracer.start_as_current_span(name, record_exception=False, set_status_on_exception=False) if tracer else nullcontext()
    with span('validate'):
        validate_message(message)
    steps.append('validate')
    with span('select_rule'):
        rule = select_rule(message)
    steps.append('select_rule')
    with span('diagnose'):
        result = dict(RULES[rule]) if rule else None
    steps.append('diagnose')
    return {'steps': steps, 'diagnosis': result}


def diagnose(message):
    return inspect(message)['diagnosis']


def demo():
    inputs = json.loads((LAB / 'diagnosis-inputs.json').read_text())
    reference = json.loads((LAB / 'evaluation-fixture.json').read_text())
    if inputs['synthetic'] is not True or not obs_eval.label(inputs['version']):
        raise ValueError('Expected synthetic diagnostic inputs')
    seen = set()
    rows, computed, baseline = [], [], []
    for case in inputs['cases']:
        if set(case) != {'id', 'message'} or not obs_eval.label(case['id']) or case['id'] in seen:
            raise ValueError('Invalid diagnostic case')
        seen.add(case['id'])
        result = inspect(case['message'])
        if result['diagnosis'] is None:
            raise ValueError('Demo cases must describe an issue')
        rows.append({'case': case['id'], **result})
        computed.append({'case': case['id'], 'execution': 'completed', 'diagnosis': result['diagnosis']})
        baseline.append({'case': case['id'], 'execution': 'completed', 'diagnosis': dict(RULES['route_unavailable'])})
    if seen != {case['id'] for case in reference['cases']}:
        raise ValueError('Input and evaluation case IDs differ')
    evaluation = obs_eval.evaluate({'synthetic': True, 'version': reference['version'],
                                    'cases': reference['cases'],
                                    'workflows': {'rules': computed, 'baseline': baseline}})
    return {'synthetic': True, 'input_version': inputs['version'], 'cases': rows, 'evaluation': evaluation,
            'note': 'Fictional rules and expected labels. No model, SAP system or human review ran.'}
