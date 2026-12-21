"""Small offline workflow and reusable metadata-only span recorder."""
from contextlib import contextmanager
from datetime import datetime, timezone
import time
import uuid

import obs_diagnosis
import obs_eval


class Recorder:
    """Record a single synthetic trace; a failed writer never changes the task."""
    def __init__(self, writer=None):
        self.writer = writer
        self.trace_id = str(uuid.uuid4())
        self.events = []
        self.failures = 0

    @contextmanager
    def span(self, kind, parent=None):
        event = {'event_id': str(uuid.uuid4()), 'timestamp': datetime.now(timezone.utc).isoformat(),
                 'event_type': kind, 'source': 'offline-demo', 'schema_version': 1,
                 'trace_id': self.trace_id, 'span_id': str(uuid.uuid4()), 'parent_span_id': parent,
                 'status': 'ok', 'duration_ms': None, 'input_tokens': None, 'output_tokens': None,
                 'provenance': 'synthetic'}
        self.events.append(event)
        started = time.monotonic_ns()
        try:
            yield event
        except Exception:
            event['status'] = 'error'
            raise
        finally:
            event['duration_ms'] = (time.monotonic_ns() - started) // 1_000_000
            if self.writer is not None:
                try:
                    if self.writer(dict(event)) is False:
                        self.failures += 1
                except Exception:
                    self.failures += 1


_DEFAULT_USAGE = object()


class MockProvider:
    """Return fictional token counts; injected timeouts do not perform I/O or wait."""
    def __init__(self, *, timeouts=0, usage=_DEFAULT_USAGE):
        if type(timeouts) is not int or timeouts < 0:
            raise ValueError('Timeout count must be a nonnegative integer')
        self.timeouts = timeouts
        self.usage = {'input_tokens': 120, 'output_tokens': 24} if usage is _DEFAULT_USAGE else usage
        self.attempts = 0

    def generate(self, rule):
        self.attempts += 1
        if self.attempts <= self.timeouts:
            raise TimeoutError('Synthetic timeout')
        if rule not in obs_diagnosis.RULES:
            raise ValueError('Synthetic example requires a known issue')
        return {'diagnosis': dict(obs_diagnosis.RULES[rule]), 'usage': self.usage}


def checked_response(response):
    if not isinstance(response, dict) or set(response) != {'diagnosis', 'usage'}:
        raise ValueError('Invalid structured model response')
    diagnosis = dict(obs_eval.diagnosis(response['diagnosis'], expected=True))
    usage = response['usage']
    if usage is not None:
        if not isinstance(usage, dict) or set(usage) != {'input_tokens', 'output_tokens'}:
            raise ValueError('Invalid reported usage')
        if any(value is not None and (type(value) is not int or value < 0) for value in usage.values()):
            raise ValueError('Invalid reported usage')
        usage = dict(usage)
    return diagnosis, usage


def execute(message, provider, *, writer=None, max_attempts=2):
    """Call two local tools and a supplied provider; never record their input or output."""
    if type(max_attempts) is not int or not 1 <= max_attempts <= 5:
        raise ValueError('Attempt limit must be between 1 and 5')
    recorder = Recorder(writer)
    steps = []
    with recorder.span('task') as task:
        with recorder.span('tool', task['span_id']):
            obs_diagnosis.validate_message(message)
        steps.append('validate_message')
        with recorder.span('tool', task['span_id']):
            rule = obs_diagnosis.select_rule(message)
        steps.append('select_rule')
        for attempt in range(1, max_attempts + 1):
            try:
                with recorder.span('model', task['span_id']) as model:
                    diagnosis, usage = checked_response(provider.generate(rule))
                    if usage is not None:
                        model['input_tokens'] = usage['input_tokens']
                        model['output_tokens'] = usage['output_tokens']
            except TimeoutError:
                if attempt == max_attempts:
                    raise
            else:
                steps.append('mock_generation' if isinstance(provider, MockProvider) else 'provider_generation')
                break
    provenance = ('unknown' if usage is None else
                  'synthetic mock report' if isinstance(provider, MockProvider) else 'supplied provider report')
    return {'diagnosis': diagnosis, 'usage': usage, 'usage_provenance': provenance,
            'usage_scope': 'successful_attempt_only', 'total_usage': usage if attempt == 1 else None,
            'steps': steps,
            'attempts': attempt, 'events': recorder.events, 'recording_failures': recorder.failures}
