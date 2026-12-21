"""Read-only, project-scoped observability inventory. Never print config values."""
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import shutil
import stat
import subprocess
import tempfile
import threading

import obs_store

ROOT = Path(__file__).resolve().parent.parent
AGENTS = ('codex', 'claude', 'opencode', 'gemini', 'copilot')
OTEL_NAMES = ('OTEL_EXPORTER_OTLP_ENDPOINT', 'OTEL_EXPORTER_OTLP_HEADERS',
              'OTEL_EXPORTER_OTLP_PROTOCOL', 'OTEL_EXPORTER_OTLP_TRACES_ENDPOINT',
              'OTEL_EXPORTER_OTLP_TRACES_HEADERS', 'OTEL_TRACES_EXPORTER',
              'OTEL_METRICS_EXPORTER', 'OTEL_LOGS_EXPORTER', 'OTEL_SERVICE_NAME')
LANGFUSE_NAMES = ('LANGFUSE_PUBLIC_KEY', 'LANGFUSE_SECRET_KEY', 'LANGFUSE_BASE_URL', 'LANGFUSE_HOST')
AGENT_ENV_NAMES = ('CLAUDE_CODE_ENABLE_TELEMETRY',)
MAX_CONFIG = 65536


def project_hooks(root, relative, adapter):
    """Inspect one fixed project file; only recognized event names leave this function."""
    path = Path(root) / relative
    result = {'state': 'absent', 'known_events': [], 'workbench_events': [], 'declared_disabled': None}
    if path.parent.is_symlink() or path.is_symlink():
        return dict(result, state='unavailable')
    if not path.exists():
        return result
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
        with os.fdopen(fd, 'rb') as stream:
            metadata = os.fstat(stream.fileno())
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > MAX_CONFIG:
                return dict(result, state='unavailable')
            data = stream.read(MAX_CONFIG + 1)
        if len(data) > MAX_CONFIG:
            return dict(result, state='unavailable')
        document = json.loads(data)
        if not isinstance(document, dict) or not isinstance(document.get('hooks', {}), dict):
            raise ValueError('Invalid hook document')
        disabled = document.get('disableAllHooks')
        if disabled is not None and type(disabled) is not bool:
            raise ValueError('Invalid disabled setting')
        expected = 'python3 tools/obs_store.py' + (' codex' if adapter == 'codex' else '')
        known, matched = set(), set()
        for name, entries in document.get('hooks', {}).items():
            if name not in obs_store.HOOKS or (adapter == 'codex' and name == 'PostToolUseFailure'):
                continue
            if not isinstance(entries, list):
                raise ValueError('Invalid hook entries')
            known.add(name)
            for entry in entries:
                if not isinstance(entry, dict) or not isinstance(entry.get('hooks'), list):
                    raise ValueError('Invalid hook entries')
                for hook in entry['hooks']:
                    if not isinstance(hook, dict):
                        raise ValueError('Invalid hook entry')
                    if hook.get('type') == 'command' and hook.get('command') == expected:
                        matched.add(name)
        return {'state': 'configured' if matched else 'detected', 'known_events': sorted(known),
                'workbench_events': sorted(matched), 'declared_disabled': disabled}
    except OSError:
        return dict(result, state='unavailable')
    except (ValueError, TypeError, UnicodeError, RecursionError):
        return dict(result, state='invalid')


def parse_version(text):
    if not isinstance(text, str) or len(text) > 128:
        return None
    match = re.fullmatch(r'\s*(?:(?:codex(?:-cli)?|claude(?:-code)?|opencode|gemini|copilot)\s+)?v?'
                         r'(\d{1,4}\.\d{1,4}\.\d{1,6}(?:-(?:alpha|beta|rc|dev|nightly)(?:[.-]\d+){0,4})?)\s*',
                         text, re.IGNORECASE)
    return match.group(1) if match else None


def version(executable):
    """Run an explicitly requested version check in a disposable home with no inherited secrets."""
    try:
        with tempfile.TemporaryDirectory() as folder:
            env = {'HOME': folder, 'USERPROFILE': folder, 'TMPDIR': folder, 'PATH': os.defpath}
            process = subprocess.Popen([str(executable), '--version'], cwd=folder, env=env,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                       start_new_session=os.name == 'posix')
            data = bytearray()
            def read():
                try:
                    while len(data) < 129:
                        chunk = os.read(process.stdout.fileno(), 129 - len(data))
                        if not chunk:
                            break
                        data.extend(chunk)
                except OSError:
                    pass
            thread = threading.Thread(target=read, daemon=True)
            thread.start()
            def stop():
                try:
                    if os.name == 'posix':
                        os.killpg(process.pid, signal.SIGKILL)
                    else:
                        process.kill()
                except (OSError, ProcessLookupError):
                    pass
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                stop()
                process.wait(timeout=1)
            thread.join(timeout=.2)
            if thread.is_alive():
                stop()
                thread.join(timeout=1)
            if not thread.is_alive():
                process.stdout.close()
            if process.returncode or thread.is_alive() or len(data) > 128:
                return None
            return parse_version(bytes(data).decode('ascii'))
    except (OSError, UnicodeError, subprocess.TimeoutExpired):
        return None


def dependency(name):
    try:
        return 'detected' if importlib.util.find_spec(name) else 'unknown'
    except (ImportError, ValueError, AttributeError):
        return 'unknown'


def exporter_setting(env, name):
    if name not in env:
        return 'unknown'
    value = env[name]
    if not isinstance(value, str):
        return 'other_or_multiple'
    normalized = value.strip().lower()
    supported = {'otlp', 'console', 'none'}
    if name == 'OTEL_METRICS_EXPORTER':
        supported.add('prometheus')
    return normalized if normalized in supported else 'other_or_multiple'


def report(*, root=ROOT, environ=None, probe_versions=False):
    env = os.environ if environ is None else environ
    executables = {name: shutil.which(name) for name in AGENTS}
    versions = {name: ('not_checked' if not probe_versions else
                       (version(path) or 'unknown') if path else 'unknown')
                for name, path in executables.items()}
    return {
        'agents': {name: 'detected' if path else 'unknown' for name, path in executables.items()},
        'versions': versions,
        'dependencies': {label: dependency(module) for label, module in (
            ('mcp', 'mcp'), ('jsonschema', 'jsonschema'), ('requests', 'requests'), ('otel_sdk', 'opentelemetry.sdk.trace'),
            ('otel_http_exporter', 'opentelemetry.exporter.otlp.proto.http.trace_exporter'))},
        'documented': {'codex_project_hooks': True, 'claude_project_hooks': True,
                       'codex_native_otel': True, 'claude_native_otel': True},
        'project_hooks': {
            'codex': project_hooks(root, '.codex/hooks.json', 'codex'),
            'claude_project': project_hooks(root, '.claude/settings.json', 'claude'),
            'claude_local': project_hooks(root, '.claude/settings.local.json', 'claude'),
        },
        'otel_environment_names_present': [name for name in OTEL_NAMES if name in env],
        'otel_exporter_settings': {signal: exporter_setting(env, name) for signal, name in (
            ('traces', 'OTEL_TRACES_EXPORTER'), ('metrics', 'OTEL_METRICS_EXPORTER'),
            ('logs', 'OTEL_LOGS_EXPORTER'))},
        'langfuse_environment_names_present': [name for name in LANGFUSE_NAMES if name in env],
        'agent_environment_names_present': [name for name in AGENT_ENV_NAMES if name in env],
        'langfuse_plugin': 'unknown', 'local_services': 'not_checked',
        'local_recording_opt_in': env.get('WORKBENCH_OBS_ENABLE') == '1',
        'local_export': 'implemented', 'remote_export': 'unknown',
        'locally_verified': 'unknown', 'backend_verified': 'unknown',
        'note': 'Presence or a project registration does not establish trust, execution or backend delivery.',
    }


def human(report):
    lines = ['Observability doctor · current Python and project scope', 'Agents:']
    lines.extend(f"  {name}: {state}; version {report['versions'][name]}"
                 for name, state in report['agents'].items())
    lines.append('Optional dependencies:')
    lines.extend(f'  {name}: {state}' for name, state in report['dependencies'].items())
    lines.append('Project hook files:')
    for name, row in report['project_hooks'].items():
        events = ', '.join(row['workbench_events']) or 'none identified'
        disabled = 'declared disabled' if row['declared_disabled'] else 'effective state unknown'
        lines.append(f"  {name}: {row['state']}; Workbench events: {events}; {disabled}")
    lines.append('Recognized OTEL names present: ' + (', '.join(report['otel_environment_names_present']) or 'none'))
    lines.append('OTEL exporter settings: ' + ', '.join(f'{key}={value}' for key, value in report['otel_exporter_settings'].items()))
    lines.append('Recognized Langfuse names present: ' + (', '.join(report['langfuse_environment_names_present']) or 'none'))
    lines.append('Recognized agent telemetry names present: ' + (', '.join(report['agent_environment_names_present']) or 'none'))
    lines.append('Documented: Codex and Claude project hooks and native OTEL; installed-version support is unknown.')
    lines.append('Langfuse plugin: unknown; local services: not checked')
    lines.append('Local recording opt-in: ' + ('set' if report['local_recording_opt_in'] else 'not set'))
    lines.append('Local JSON and CSV export: implemented')
    lines.append('Local verification: unknown')
    lines.append('Backend verification: unknown')
    lines.append(report['note'])
    return '\n'.join(lines)
