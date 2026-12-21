"""Compare memory and file-backed Collector queues after a process kill."""
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
import json
import socket
import subprocess
import time


def worker(binary):
    import requests
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest, ExportTraceServiceResponse
    import obs_diagnosis

    message = {'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'up'}
    expected = obs_diagnosis.inspect(message)

    def experiment(persistent):
        gate, failed = Event(), Event()
        lock = Lock()
        received = []

        class Sink(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                length = int(self.headers.get('Content-Length', '0'))
                if self.path != '/v1/traces' or not 0 < length <= 1000000:
                    self.send_error(400)
                    return
                body = self.rfile.read(length)
                if not gate.is_set():
                    self.send_response(503)
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    failed.set()
                    return
                parsed = ExportTraceServiceRequest()
                parsed.ParseFromString(body)
                with lock:
                    received.append(parsed)
                response = ExportTraceServiceResponse().SerializeToString()
                self.send_response(200)
                self.send_header('Content-Type', 'application/x-protobuf')
                self.send_header('Content-Length', str(len(response)))
                self.end_headers()
                self.wfile.write(response)

        sink = ThreadingHTTPServer(('127.0.0.1', 0), Sink)
        thread = Thread(target=sink.serve_forever, daemon=True)
        thread.start()
        collector = None
        try:
            with closing(socket.socket()) as sock:
                sock.bind(('127.0.0.1', 0))
                port = sock.getsockname()[1]
            with TemporaryDirectory() as tmp:
                directory = Path(tmp)
                storage = directory / 'queue'
                storage.mkdir(mode=0o700)
                extensions = ('extensions:\n  file_storage:\n    directory: ' + json.dumps(str(storage)) +
                              '\n    fsync: true\n') if persistent else ''
                storage_ref = '      storage: file_storage\n' if persistent else ''
                enabled = '  extensions: [file_storage]\n' if persistent else ''
                config = directory / 'collector.yaml'
                config.write_text(extensions + f"""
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
      enabled: true
      num_consumers: 1
      queue_size: 10
{storage_ref}    retry_on_failure:
      enabled: true
      initial_interval: 0.1s
      max_interval: 0.2s
      max_elapsed_time: 30s
service:
{enabled}  telemetry:
    metrics:
      level: none
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp_http]
""")
                def start():
                    process = subprocess.Popen([binary, '--config', str(config)], env={},
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    deadline = time.monotonic() + 8
                    while True:
                        if process.poll() is not None:
                            raise ValueError('Collector stopped during startup')
                        try:
                            with socket.create_connection(('127.0.0.1', port), timeout=.2):
                                return process
                        except OSError:
                            if time.monotonic() >= deadline:
                                process.kill()
                                process.wait()
                                raise ValueError('Collector startup timed out')
                            time.sleep(.05)

                collector = start()
                acknowledgements = []
                memory = InMemorySpanExporter()
                session = requests.Session()
                session.trust_env = False
                upstream = OTLPSpanExporter(endpoint=f'http://127.0.0.1:{port}/v1/traces',
                                            timeout=1, session=session)

                class RecordExport(SpanExporter):
                    def export(self, spans):
                        result = upstream.export(spans)
                        acknowledgements.append(result)
                        return result

                    def shutdown(self):
                        upstream.shutdown()

                provider = TracerProvider(resource=Resource({'service.name': 'workbench-synthetic'}))
                provider.add_span_processor(SimpleSpanProcessor(memory))
                provider.add_span_processor(SimpleSpanProcessor(RecordExport()))
                try:
                    tracer = provider.get_tracer('workbench.synthetic.diagnosis')
                    with tracer.start_as_current_span('diagnostic_workflow', record_exception=False,
                                                      set_status_on_exception=False):
                        outcome = obs_diagnosis.inspect(message, tracer=tracer)
                    provider.force_flush()
                finally:
                    provider.shutdown()
                generated = memory.get_finished_spans()
                original = {s.context.span_id.to_bytes(8, 'big') for s in generated}
                if (outcome != expected or len(original) != 4 or
                        acknowledgements != [SpanExportResult.SUCCESS] * 4 or not failed.wait(5)):
                    raise ValueError('Expected four acknowledged spans during the outage')
                with lock:
                    if received:
                        raise ValueError('Unexpected delivery during outage')
                collector.kill()
                collector.wait(timeout=5)
                collector = None
                gate.set()
                collector = start()
                deadline = time.monotonic() + (7 if persistent else 1)
                while time.monotonic() < deadline:
                    with lock:
                        spans = [s for req in received for resource in req.resource_spans
                                 for scope in resource.scope_spans for s in scope.spans]
                    if persistent and len(spans) >= 4:
                        break
                    time.sleep(.05)
                time.sleep(.3)
                with lock:
                    requests_seen = list(received)
                spans = []
                for request in requests_seen:
                    for resource in request.resource_spans:
                        if [(a.key, a.value.string_value) for a in resource.resource.attributes] != [
                                ('service.name', 'workbench-synthetic')]:
                            raise ValueError('Unexpected resource')
                        for scope in resource.scope_spans:
                            if scope.scope.name != 'workbench.synthetic.diagnosis':
                                raise ValueError('Unexpected scope')
                            for span in scope.spans:
                                if span.attributes or span.events or span.links:
                                    raise ValueError('Unexpected span content')
                                spans.append(span)
                delivered = [span.span_id for span in spans]
                if len(delivered) != len(set(delivered)) or not set(delivered) <= original:
                    raise ValueError('Unexpected or duplicate span')
                source = {s.context.span_id.to_bytes(8, 'big'): s for s in generated}
                for span in spans:
                    original_span = source[span.span_id]
                    expected_parent = (original_span.parent.span_id.to_bytes(8, 'big')
                                       if original_span.parent else b'')
                    if (span.name != original_span.name or span.parent_span_id != expected_parent or
                            span.trace_id != original_span.context.trace_id.to_bytes(16, 'big')):
                        raise ValueError('Recovered span links differ from the source')
                if persistent and set(delivered) != original:
                    raise ValueError('Not all acknowledged spans were recovered')
                if not persistent and delivered:
                    raise ValueError('Unexpected recovery from an in-memory queue')
                return {'producer_spans': len(original), 'producer_acknowledged': len(acknowledgements),
                        'recovered': len(delivered), 'missing': len(original - set(delivered)),
                        'diagnosis': outcome['diagnosis']}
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

    version = subprocess.check_output([binary, '--version'], env={}, text=True, timeout=5).strip()
    return {'synthetic': True, 'collector_version': version,
            'memory': experiment(False), 'file_storage': experiment(True),
            'note': 'Forced process kill during a local 503 outage. No host failure or remote backend.'}
