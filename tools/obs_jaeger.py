"""Opt-in SDK → Collector → local Jaeger ingestion and query experiment."""
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys


def run_demo(collector, jaeger, *, restart=False, recovery=False, verify=False):
    try:
        installed = importlib.util.find_spec('opentelemetry.sdk.trace') and importlib.util.find_spec(
            'opentelemetry.exporter.otlp.proto.http.trace_exporter')
    except ModuleNotFoundError:
        installed = False
    if not installed:
        raise ValueError('Install the optional OpenTelemetry SDK and OTLP HTTP exporter')
    if verify and not importlib.util.find_spec('mcp'):
        raise ValueError('Install the optional MCP SDK')
    paths = [Path(value).expanduser().resolve() for value in (collector, jaeger)]
    if any(not path.is_file() or not os.access(path, os.X_OK) for path in paths):
        raise ValueError('Collector and Jaeger binaries must exist and be executable')
    mode = 'restart' if restart else 'recovery' if recovery else 'verify' if verify else 'worker'
    proc = subprocess.Popen([sys.executable, '-B', str(Path(__file__).resolve()), mode, *map(str, paths)],
                            env={}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True)
    try:
        stdout, _ = proc.communicate(timeout=60 if restart else 45)
    except subprocess.TimeoutExpired as exc:
        if os.name == 'posix':
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
        proc.communicate()
        raise ValueError('Local backend experiment timed out') from exc
    if proc.returncode:
        raise ValueError('Local backend experiment could not verify the trace')
    return json.loads(stdout)


def worker(collector_binary, jaeger_binary, *, storage='memory', restart=False, recovery=False, verify=False):
    from tempfile import TemporaryDirectory
    import select
    import socket
    import time
    import requests
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    import obs_diagnosis

    def free_ports(count):
        with closing_sockets(count) as sockets:
            return [s.getsockname()[1] for s in sockets]

    from contextlib import contextmanager
    @contextmanager
    def closing_sockets(count):
        sockets = []
        try:
            for _ in range(count):
                sock = socket.socket()
                sock.bind(('127.0.0.1', 0))
                sockets.append(sock)
            yield sockets
        finally:
            for sock in sockets:
                sock.close()

    def start(binary, config, port):
        clean_env = ({'OTEL_TRACES_SAMPLER': 'always_off', 'OTEL_TRACES_EXPORTER': 'none',
                      'OTEL_EXPORTER_OTLP_ENDPOINT': f'http://127.0.0.1:{probe.getsockname()[1]}'}
                     if binary == jaeger_binary else {})
        process = subprocess.Popen([binary, '--config', str(config)], env=clean_env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.monotonic() + 8
        while True:
            if process.poll() is not None:
                raise ValueError('Local service failed to start')
            try:
                with socket.create_connection(('127.0.0.1', port), timeout=.2):
                    return process
            except OSError:
                if time.monotonic() >= deadline:
                    process.kill()
                    process.wait()
                    raise ValueError('Local service did not start')
                time.sleep(.05)

    def stop(process):
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                return False
        return process is not None and process.returncode == 0

    backend_ingest, backend_query, backend_grpc, collector_port = free_ports(4)
    probe = socket.socket()
    probe.bind(('127.0.0.1', 0))
    probe.listen(16)
    probe.setblocking(False)

    def check_self_tracing():
        if select.select([probe], [], [], 0)[0]:
            raise ValueError('Unexpected Jaeger self-tracing connection')

    backend = collector = proxy = None
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if storage not in {'memory', 'badger'}:
            raise ValueError('Unknown local storage')
        data_dir = folder / 'badger'
        data_dir.mkdir(mode=0o700)
        storage_config = ('memory:\n          max_traces: 100' if storage == 'memory' else
                          'badger:\n          directories:\n            keys: ' + json.dumps(str(data_dir)) +
                          '\n            values: ' + json.dumps(str(data_dir)) +
                          '\n          ephemeral: false\n          ttl:\n            spans: 48h')
        backend_config = folder / 'jaeger.yaml'
        backend_config.write_text(f"""
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:{backend_ingest}
exporters:
  jaeger_storage_exporter:
    trace_storage: local
extensions:
  jaeger_storage:
    backends:
      local:
        {storage_config}
  jaeger_query:
    storage:
      traces: local
    http:
      endpoint: 127.0.0.1:{backend_query}
    grpc:
      endpoint: 127.0.0.1:{backend_grpc}
service:
  extensions: [jaeger_storage, jaeger_query]
  telemetry:
    metrics:
      level: none
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
""")
        if recovery:
            from obs_backend_recovery import FaultGate
            proxy = FaultGate(backend_ingest)
        destination = proxy.port if proxy else backend_ingest
        queue_config = ('enabled: true\n      num_consumers: 1\n      queue_size: 10' if recovery else 'enabled: false')
        retry_config = ('enabled: true\n      initial_interval: 0.1s\n      max_interval: 0.2s\n      max_elapsed_time: 20s'
                        if recovery else 'enabled: false')
        collector_config = folder / 'collector.yaml'
        collector_config.write_text(f"""
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:{collector_port}
exporters:
  otlp_http:
    endpoint: http://127.0.0.1:{destination}
    compression: none
    sending_queue:
      {queue_config}
    retry_on_failure:
      {retry_config}
service:
  telemetry:
    metrics:
      level: none
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp_http]
""")
        try:
            if not recovery:
                backend = start(jaeger_binary, backend_config, backend_query)
            collector = start(collector_binary, collector_config, collector_port)
            if verify:
                import obs_verify
                report = obs_verify.run(folder, collector_port, backend_query)
                check_self_tracing()
                report['self_trace_connections'] = 0
                return report
            message = {'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'up'}
            expected = obs_diagnosis.inspect(message)

            def send():
                memory = InMemorySpanExporter()
                outcomes = []
                session = requests.Session()
                session.trust_env = False
                exporter = OTLPSpanExporter(endpoint=f'http://127.0.0.1:{collector_port}/v1/traces',
                                            timeout=1, session=session)

                class Track(SpanExporter):
                    def export(self, spans):
                        result = exporter.export(spans)
                        outcomes.append(result)
                        return result
                    def shutdown(self):
                        exporter.shutdown()

                provider = TracerProvider(resource=Resource({'service.name': 'workbench-synthetic'}))
                provider.add_span_processor(SimpleSpanProcessor(memory))
                provider.add_span_processor(SimpleSpanProcessor(Track()))
                try:
                    tracer = provider.get_tracer('workbench.synthetic.diagnosis')
                    with tracer.start_as_current_span('diagnostic_workflow', record_exception=False,
                                                      set_status_on_exception=False):
                        result = obs_diagnosis.inspect(message, tracer=tracer)
                    provider.force_flush()
                finally:
                    provider.shutdown()
                if result != expected:
                    raise ValueError('Diagnostic result changed')
                return result, memory.get_finished_spans(), outcomes

            if recovery:
                try:
                    with socket.create_connection(('127.0.0.1', backend_query), timeout=.2):
                        raise ValueError('Backend query unexpectedly available')
                except OSError:
                    pass
            actual, original, acknowledgements = send()
            if len(original) != 4 or acknowledgements != [SpanExportResult.SUCCESS] * 4:
                raise ValueError('Expected four acknowledged SDK exports')
            if recovery:
                if not proxy.failed.wait(5):
                    raise ValueError('Expected a downstream rejection')
                rejected_before, forwarded_before = proxy.snapshot()
                if not rejected_before or forwarded_before:
                    raise ValueError('Unexpected delivery before backend recovery')
                backend = start(jaeger_binary, backend_config, backend_query)
                proxy.allow.set()
            root = next(span for span in original if span.name == 'diagnostic_workflow')
            trace = f'{root.context.trace_id:032x}'
            session = requests.Session()
            session.trust_env = False
            def fetch():
                response = session.get(f'http://127.0.0.1:{backend_query}/api/v3/traces/{trace}', timeout=1)
                if response.status_code == 404:
                    return []
                response.raise_for_status()
                if response.ok:
                    body = response.json()
                    resources = body.get('result', {}).get('resourceSpans', [])
                    items = []
                    for resource in resources:
                        if resource.get('resource', {}).get('attributes') != [
                                {'key': 'service.name', 'value': {'stringValue': 'workbench-synthetic'}}]:
                            raise ValueError('Unexpected backend resource attributes')
                        for scope in resource['scopeSpans']:
                            if scope.get('scope') != {'name': 'workbench.synthetic.diagnosis'}:
                                raise ValueError('Unexpected backend instrumentation scope')
                            items.extend(scope['spans'])
                    return items
                raise ValueError('Backend query failed')

            deadline = time.monotonic() + 8
            spans = []
            while time.monotonic() < deadline:
                spans = fetch()
                if len(spans) >= 4:
                    break
                time.sleep(.1)
            source = {f'{s.context.span_id:016x}': s for s in original}
            def verify(items):
                if len(items) != 4:
                    raise ValueError('Backend did not return four spans')
                for span in items:
                    sid = decode_id(span.get('spanId'), 8)
                    parent = decode_id(span.get('parentSpanId'), 8) if span.get('parentSpanId') else None
                    stored_trace = decode_id(span.get('traceId'), 16)
                    obj = source.get(sid)
                    expected_parent = f'{obj.parent.span_id:016x}' if obj and obj.parent else None
                    if not obj or span.get('name') != obj.name or parent != expected_parent or stored_trace != trace:
                        raise ValueError('Backend trace differs from SDK spans')
                    if span.get('attributes') or span.get('events') or span.get('links'):
                        raise ValueError('Unexpected backend span content')
                if len({decode_id(s['spanId'], 8) for s in items}) != 4:
                    raise ValueError('Duplicate backend span')
            verify(spans)
            if recovery:
                time.sleep(.3)
                rejected, forwarded = proxy.snapshot()
                original_ids = {s.context.span_id.to_bytes(8, 'big') for s in original}
                if (not set(rejected) <= original_ids or len(forwarded) != 4
                        or set(forwarded) != original_ids):
                    raise ValueError('Forwarded spans differ from the original trace')
                session.close()
                check_self_tracing()
                return {'synthetic': True, 'backend_before': 'unavailable', 'sdk_acknowledged': len(acknowledgements),
                        'downstream_rejections': len(rejected), 'forwarded_spans': len(forwarded),
                        'duplicates_observed': len(forwarded) - len(set(forwarded)),
                        'queried_spans': len(spans), 'matching_ids_and_links': True,
                        'backend_verified': True, 'diagnosis_unchanged': actual == expected,
                        'self_trace_connections': 0,
                        'note': 'Temporary loopback outage and in-memory queue. No process restart or remote backend.'}
            session.close()
            if restart:
                stop(collector)
                collector = None
            graceful = stop(backend)
            backend = None
            if restart:
                if not graceful:
                    raise ValueError('Backend did not shut down cleanly')
                backend = start(jaeger_binary, backend_config, backend_query)
                session = requests.Session()
                session.trust_env = False
                after = fetch()
                if storage == 'badger':
                    verify(after)
                elif after:
                    raise ValueError('Unexpected trace after memory backend restart')
                control = None
                if storage == 'badger':
                    session.close()
                    if not stop(backend):
                        raise ValueError('Backend did not shut down cleanly')
                    backend = None
                    empty = folder / 'empty-badger'
                    empty.mkdir(mode=0o700)
                    backend_config.write_text(backend_config.read_text().replace(json.dumps(str(data_dir)), json.dumps(str(empty))))
                    backend = start(jaeger_binary, backend_config, backend_query)
                    session = requests.Session()
                    session.trust_env = False
                    control = len(fetch())
                    if control:
                        raise ValueError('Unexpected trace in fresh storage')
                check_self_tracing()
                return {'storage': storage, 'before_restart': 4, 'after_restart': len(after),
                        'fresh_directory': control, 'matching_ids_and_links': bool(after), 'clean_shutdown': graceful,
                        'self_trace_connections': 0,
                        'note': 'Clean process restart. No crash or host failure tested.'}
            session = requests.Session()
            session.trust_env = False
            try:
                session.get(f'http://127.0.0.1:{backend_query}/api/v3/traces/{trace}', timeout=1)
            except requests.RequestException:
                unavailable = True
            else:
                unavailable = False
            later, _, failures = send()
            if not unavailable or later != expected or not failures or all(x == SpanExportResult.SUCCESS for x in failures):
                raise ValueError('Backend outage not observed')
            check_self_tracing()
            return {'synthetic': True, 'backend': 'Jaeger in-memory', 'backend_verified': True,
                    'query_api': 'Jaeger v3 HTTP', 'sdk_spans': 4, 'queried_spans': len(spans),
                    'matching_ids_and_links': True, 'span_attributes': 0,
                    'resource': {'service.name': 'workbench-synthetic'},
                    'self_trace_connections': 0,
                    'backend_stopped': {'query': 'unavailable', 'export_failure_observed': True,
                                        'diagnosis_unchanged': later == actual},
                    'note': 'Temporary loopback services. No persistent storage or remote backend.'}
        finally:
            stop(collector)
            stop(backend)
            try:
                if proxy:
                    proxy.close()
                check_self_tracing()
            finally:
                probe.close()


def decode_id(value, size):
    import base64
    if not isinstance(value, str):
        raise ValueError('Missing identifier in backend response')
    if len(value) == 2 * size and all(c in '0123456789abcdefABCDEF' for c in value):
        return value.lower()
    raw = base64.b64decode(value, validate=True)
    if len(raw) != size:
        raise ValueError('Unexpected identifier length')
    return raw.hex()


if __name__ == '__main__' and len(sys.argv) == 4:
    if sys.argv[1] == 'worker':
        print(json.dumps(worker(*sys.argv[2:])))
    elif sys.argv[1] == 'restart':
        print(json.dumps({'synthetic': True,
                          'memory': worker(*sys.argv[2:], storage='memory', restart=True),
                          'badger': worker(*sys.argv[2:], storage='badger', restart=True)}))
    elif sys.argv[1] == 'recovery':
        print(json.dumps(worker(*sys.argv[2:], recovery=True)))
    elif sys.argv[1] == 'verify':
        print(json.dumps(worker(*sys.argv[2:], verify=True)))
