"""Directly instrument a fictional, versioned skill in a disposable local store."""
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import uuid

import obs_store as store
import obs_diagnosis
import obs_eval


def event(kind, version, correlation=None, duration=None):
    row = dict.fromkeys(store.OPTIONAL)
    row.update(event_id=str(uuid.uuid4()), timestamp=datetime.now(timezone.utc).isoformat(),
               event_type=kind, source='skill-demo', schema_version=2, provenance='synthetic',
               skill_id='demo-diagnosis', skill_version=version,
               skill_detection_source='registry' if kind == 'SkillDiscovered' else 'explicit',
               correlation_id=correlation, duration_ms=duration,
               status='ok' if kind == 'SkillCompleted' else 'error' if kind == 'SkillFailed' else None)
    store.validate(row)
    return row


def emit(row):
    # Losing telemetry must not change the synthetic skill's result.
    try:
        store.save(row)
    except (ValueError, OSError, sqlite3.Error, RuntimeError):
        pass


def observe(kind, version, correlation=None, duration=None):
    try:
        emit(event(kind, version, correlation, duration))
    except (ValueError, TypeError, OSError, sqlite3.Error, RuntimeError):
        pass


def invoke(version, message, key):
    try:
        call = store.pseudonym(key, 'skill-demo:invocation', str(uuid.uuid4())) if key else None
    except (ValueError, TypeError):
        call = None
    if call:
        observe('SkillInvoked', version, call)
    started = time.monotonic_ns()
    try:
        # Both versions execute a real validation. Version 1 always recommends retry.
        actual = obs_diagnosis.diagnose(message)
        result = dict(obs_diagnosis.RULES['route_unavailable']) if version == '1' else actual
    except ValueError:
        elapsed = (time.monotonic_ns() - started) // 1_000_000
        if call:
            observe('SkillFailed', version, call, elapsed)
        return None
    elapsed = (time.monotonic_ns() - started) // 1_000_000
    if call:
        observe('SkillCompleted', version, call, elapsed)
    return result


def analyze(events):
    records = defaultdict(list)
    counts = {v: {'discovered': 0, 'invoked': 0, 'completed': 0, 'failed': 0,
                  'incomplete': 0, 'ambiguous': 0, 'durations_ms': []} for v in ('1', '2')}
    for row in events:
        if row['source'] != 'skill-demo':
            continue
        store.validate(row)
        version, kind = row['skill_version'], row['event_type']
        if kind == 'SkillDiscovered':
            counts[version]['discovered'] += 1
        else:
            records[row['correlation_id']].append(row)
            if kind == 'SkillInvoked':
                counts[version]['invoked'] += 1
    for group in records.values():
        versions = {e['skill_version'] for e in group}
        starts = [e for e in group if e['event_type'] == 'SkillInvoked']
        ends = [e for e in group if e['event_type'] in {'SkillCompleted', 'SkillFailed'}]
        if len(versions) != 1 or len(starts) > 1 or len(ends) > 1:
            for version in versions:
                counts[version]['ambiguous'] += 1
        elif len(starts) != 1 or len(ends) != 1:
            counts[next(iter(versions))]['incomplete'] += 1
        else:
            target = counts[next(iter(versions))]
            target['completed' if ends[0]['event_type'] == 'SkillCompleted' else 'failed'] += 1
            target['durations_ms'].append(ends[0]['duration_ms'])
    return counts


def summarize(events):
    observed = [row for row in events if row['source'] == 'skill-demo']
    return {'state': 'available' if observed else 'empty', 'versions': analyze(observed),
            'note': 'Only explicitly instrumented synthetic skill-demo events. Hook reads are not invocations.'}


def worker():
    key = store.correlation_key()
    for version in ('1', '2'):
        descriptor = store.ROOT / 'labs/ai-observability/skill-demo' / ('v' + version) / 'SKILL.md'
        if descriptor.read_text(encoding='utf-8').splitlines()[:4] != [
                '---', 'name: demo-diagnosis', 'version: "' + version + '"', '---']:
            raise ValueError('Invalid synthetic skill descriptor')
        emit(event('SkillDiscovered', version))
    valid = {'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'up'}
    old = invoke('1', valid, key)
    new = invoke('2', valid, key)
    failed = invoke('2', {'segments': ['PRIVATE'], 'quantity': 1, 'route': 'up'}, key)
    events = store.list_events()  # Opens a new connection after all writes.
    stats = analyze(events)
    if len(events) != 8 or failed is not None:
        raise ValueError('Incomplete synthetic skill observations')
    reference = json.loads((store.ROOT / 'labs/ai-observability/evaluation-fixture.json').read_text())
    case, = [item for item in reference['cases'] if item['id'] == 'C2']
    evaluation = obs_eval.evaluate({'synthetic': True, 'version': reference['version'],
        'cases': [case],
        'workflows': {
            'v1': [{'case': 'C2', 'execution': 'completed', 'diagnosis': old}],
            'v2': [{'case': 'C2', 'execution': 'completed', 'diagnosis': new}],
        }})
    return {'synthetic': True, 'skill': 'demo-diagnosis', 'versions': stats,
            'evaluation': evaluation, 'stored_events': len(events),
            'note': 'Explicit instrumentation of a synthetic skill. Discovery is not execution.'}


def run_demo():
    with TemporaryDirectory() as folder:
        root = Path(folder)
        (root / 'tools').mkdir()
        for name in ('obs_skills.py', 'obs_store.py', 'obs_eval.py', 'obs_diagnosis.py'):
            shutil.copyfile(Path(__file__).with_name(name), root / 'tools' / name)
        fixture = root / 'labs/ai-observability'
        fixture.mkdir(parents=True)
        shutil.copyfile(store.ROOT / 'labs/ai-observability/evaluation-fixture.json', fixture / 'evaluation-fixture.json')
        for version in ('1', '2'):
            target = fixture / 'skill-demo' / ('v' + version)
            target.mkdir(parents=True)
            shutil.copyfile(store.ROOT / 'labs/ai-observability/skill-demo' / ('v' + version) / 'SKILL.md',
                            target / 'SKILL.md')
        try:
            result = subprocess.run([sys.executable, '-B', str(root / 'tools/obs_skills.py'), 'worker'],
                                    cwd=root, env={'WORKBENCH_OBS_RETENTION_DAYS': '30'},
                                    text=True, capture_output=True, timeout=15)
        except subprocess.TimeoutExpired as exc:
            raise ValueError('Synthetic skill demo timed out') from exc
        if result.returncode:
            raise ValueError('Synthetic skill demo failed')
        return json.loads(result.stdout)


if __name__ == '__main__' and sys.argv[1:] == ['worker']:
    print(json.dumps(worker()))
