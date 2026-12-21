"""Controlled downstream failure and recovery for a local Collector."""
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
import socket
import subprocess
import time


def worker(binary):
    import requests
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest, ExportTraceServiceResponse
    import obs_diagnosis

    message = {'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'up'}
    expected = obs_diagnosis.inspect(message)

    def experiment(queued):
        ready, failed = Event(), Event()
        lock = Lock()
        received, rejected = [], []

        class Sink(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                length = int(self.headers.get('Content-Length', '0'))
                if self.path != '/v1/traces' or not 0 < length <= 1000000:
                    self.send_error(400)
                    return
                data = self.rfile.read(length)
                if not ready.is_set():
                    with lock:
                        rejected.append(1)
                    self.send_response(503)
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    failed.set()
                    return
                request = ExportTraceServiceRequest()
                request.ParseFromString(data)
                with lock:
                    received.append(request)
                result = ExportTraceServiceResponse().SerializeToString()
                self.send_response(200)
                self.send_header('Content-Type', 'application/x-protobuf')
                self.send_header('Content-Length', str(len(result)))
                self.end_headers()
                self.wfile.write(result)

        sink = ThreadingHTTPServer(('127.0.0.1', 0), Sink)
        thread = Thread(target=sink.serve_forever, daemon=True)
        thread.start()
        collector = None
        try:
            with closing(socket.socket()) as sock:
                sock.bind(('127.0.0.1', 0))
                port = sock.getsockname()[1]
            with TemporaryDirectory() as tmp:
                config = Path(tmp) / 'collector.yaml'
                config.write_text(f"""
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:{port}
exporters:
  otlp_http:
    endpoint: http://127.0.0.1:{sink.server_port}
    compression: none
    sending_queue:
      enabled: {str(queued).lower()}
      num_consumers: 1
      queue_size: 10
    retry_on_failure:
      enabled: {str(queued).lower()}
      initial_interval: 0.1s
      max_interval: 0.2s
      max_elapsed_time: 10s
service:
  telemetry:
    metrics:
      level: none
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp_http]
""")
                collector = subprocess.Popen([binary, '--config', str(config)], env={},
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                deadline = time.monotonic() + 8
                while True:
                    if collector.poll() is not None:
                        raise ValueError('Collector stopped during startup')
                    try:
                        with socket.create_connection(('127.0.0.1', port), timeout=.2):
                            break
                    except OSError:
                        if time.monotonic() >= deadline:
                            raise ValueError('Collector startup timed out')
                        time.sleep(.05)

                session = requests.Session()
                session.trust_env = False
                provider = TracerProvider(resource=Resource({'service.name': 'workbench-synthetic'}))
                provider.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter(
                    endpoint=f'http://127.0.0.1:{port}/v1/traces', timeout=1, session=session)))
                try:
                    tracer = provider.get_tracer('workbench.synthetic.diagnosis')
                    with tracer.start_as_current_span('diagnostic_workflow', record_exception=False,
                                                      set_status_on_exception=False):
                        result = obs_diagnosis.inspect(message, tracer=tracer)
                    provider.force_flush()
                finally:
                    provider.shutdown()
                if result != expected or not failed.wait(5):
                    raise ValueError('Expected a rejected request and an unchanged diagnosis')
                with lock:
                    before = len(received)
                ready.set()
                deadline = time.monotonic() + (5 if queued else 1)
                while time.monotonic() < deadline:
                    with lock:
                        spans = [span for req in received for resource in req.resource_spans
                                 for scope in resource.scope_spans for span in scope.spans]
                    if queued and len(spans) >= 4:
                        break
                    time.sleep(.05)
                # Allow any immediately repeated delivery to reach the sink.
                time.sleep(.3)
                with lock:
                    accepted = list(received)
                    rejected_count = len(rejected)
                all_spans = []
                for req in accepted:
                    for resource in req.resource_spans:
                        if [(a.key, a.value.string_value) for a in resource.resource.attributes] != [
                                ('service.name', 'workbench-synthetic')]:
                            raise ValueError('Unexpected resource')
                        for scope in resource.scope_spans:
                            if scope.scope.name != 'workbench.synthetic.diagnosis':
                                raise ValueError('Unexpected scope')
                            for span in scope.spans:
                                if span.attributes or span.events or span.links:
                                    raise ValueError('Unexpected span content')
                                all_spans.append(span)
                names = {span.name: span for span in all_spans}
                if queued:
                    if len(all_spans) != 4 or len({s.span_id for s in all_spans}) != 4 or set(names) != {
                            'validate', 'select_rule', 'diagnose', 'diagnostic_workflow'}:
                        raise ValueError('Expected four distinct recovered spans')
                    root = names['diagnostic_workflow']
                    if root.parent_span_id or any(names[n].parent_span_id != root.span_id or
                            names[n].trace_id != root.trace_id for n in ('validate', 'select_rule', 'diagnose')):
                        raise ValueError('Unexpected recovered links')
                elif all_spans:
                    raise ValueError('Unexpected delivery with retry disabled')
                return {'diagnosis': result['diagnosis'], 'rejected_requests': rejected_count,
                        'before_recovery': before, 'after_recovery': len(all_spans),
                        'distinct_spans': len({s.span_id for s in all_spans})}
        finally:
            if collector is not None:
                collector.terminate()
                try:
                    collector.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    collector.kill()
                    collector.wait()
            sink.shutdown()
            sink.server_close()
            thread.join(timeout=2)

    return {'synthetic': True, 'retry_disabled': experiment(False), 'memory_queue': experiment(True),
            'note': 'Local 503 outage. The Collector remains running. No restart or persistent queue was tested.'}
