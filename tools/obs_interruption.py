"""Compare completed and forcibly interrupted synthetic tasks in temporary stores."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time

import obs_agent
import obs_diagnosis
import observability

MESSAGE = {'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'up'}
READY_TIMEOUT = 5.0


def _worker(path, ready):
    # The parent kills this process after the committed child and while the
    # task context is still open. No application data is written to the marker.
    with closing(sqlite3.connect(path)) as db:
        recorder = obs_agent.Recorder(lambda event: observability.store(db, event))
        with recorder.span('task') as task:
            with recorder.span('tool', task['span_id']):
                obs_diagnosis.validate_message(MESSAGE)
            if recorder.failures:
                raise RuntimeError('Could not save synthetic child span')
            Path(ready).touch()
            sys.stdin.buffer.read(1)


def _read(path):
    with closing(sqlite3.connect(path)) as db:
        events = [json.loads(row[0]) for row in db.execute('SELECT payload FROM events ORDER BY rowid')]
    for event in events:
        observability.validate(event)
    ids = {(event['trace_id'], event['span_id']) for event in events}
    missing = sum(event['parent_span_id'] is not None
                  and (event['trace_id'], event['parent_span_id']) not in ids for event in events)
    return {'stored_spans': len(events), 'observed_types': [event['event_type'] for event in events],
            'missing_parents': missing}


def run_demo():
    with tempfile.TemporaryDirectory(prefix='workbench-interruption-') as folder:
        root = Path(folder)
        complete_path = root / 'complete.sqlite3'
        with closing(sqlite3.connect(complete_path)) as db:
            complete = obs_agent.execute(MESSAGE, obs_agent.MockProvider(),
                                         writer=lambda event: observability.store(db, event))
            if complete['recording_failures']:
                raise RuntimeError('Could not save synthetic completed trace')
        complete_report = _read(complete_path)
        interrupted_path, ready = root / 'interrupted.sqlite3', root / 'ready'
        process = subprocess.Popen([sys.executable, '-B', str(Path(__file__).resolve()),
                                    '--worker', str(interrupted_path), str(ready)],
                                   stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            deadline = time.monotonic() + READY_TIMEOUT
            while not ready.exists():
                if process.poll() is not None:
                    raise RuntimeError('Synthetic worker exited before the interruption')
                if time.monotonic() >= deadline:
                    raise RuntimeError('Synthetic worker did not become ready')
                time.sleep(0.01)
            if process.poll() is not None:
                raise RuntimeError('Synthetic worker exited before the interruption')
            process.kill()
            process.wait(timeout=5)
            interrupted = _read(interrupted_path)
            interrupted.update(task_outcome='unknown', process_terminated=process.poll() is not None)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
            if process.stdin is not None:
                process.stdin.close()
        return {'synthetic': True, 'complete': complete_report, 'interrupted': interrupted}


if __name__ == '__main__':
    if len(sys.argv) != 4 or sys.argv[1] != '--worker':
        raise SystemExit('Run the example with workbench obs interruption-demo')
    _worker(sys.argv[2], sys.argv[3])
