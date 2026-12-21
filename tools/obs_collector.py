"""Local SDK → Collector → test receiver exercise."""
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys


def run_demo(binary, *, recovery=False, restart=False):
    try:
        installed = importlib.util.find_spec('opentelemetry.sdk.trace') and importlib.util.find_spec(
            'opentelemetry.exporter.otlp.proto.http.trace_exporter')
    except ModuleNotFoundError:
        installed = False
    if not installed:
        raise ValueError('Install the optional OpenTelemetry SDK and OTLP HTTP exporter')
    collector = Path(binary).expanduser().resolve()
    if not collector.is_file() or not os.access(collector, os.X_OK):
        raise ValueError('Collector binary is missing or not executable')
    # The whole worker process group can be stopped on timeout, including the Collector.
    mode = 'restart' if restart else 'recovery' if recovery else 'worker'
    proc = subprocess.Popen([sys.executable, '-B', str(Path(__file__).resolve()), mode, str(collector)],
                            env={}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True)
    try:
        stdout, _ = proc.communicate(timeout=40)
    except subprocess.TimeoutExpired as exc:
        if os.name == 'posix':
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
        proc.communicate()
        raise ValueError('Collector experiment timed out') from exc
    if proc.returncode:
        raise ValueError('Collector experiment could not verify the local trace')
    return json.loads(stdout)


def worker(binary):
    from contextlib import closing
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    from tempfile import TemporaryDirectory
    import socket
    import time
    import requests
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
        ExportTraceServiceRequest, ExportTraceServiceResponse)
    import obs_diagnosis

    message = {'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'up'}
    expected = obs_diagnosis.inspect(message)
    received = []

    class Sink(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            if self.path != '/v1/traces':
                self.send_error(404)
                return
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 1000000:
                self.send_error(413)
                return
            request = ExportTraceServiceRequest()
            request.ParseFromString(self.rfile.read(length))
            received.append(request)
            body = ExportTraceServiceResponse().SerializeToString()
            self.send_response(200)
            self.send_header('Content-Type', 'application/x-protobuf')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    sink = ThreadingHTTPServer(('127.0.0.1', 0), Sink)
    sink_thread = Thread(target=sink.serve_forever, daemon=True)
    sink_thread.start()
    collector = None
    try:
        with closing(socket.socket()) as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        version = subprocess.check_output([binary, '--version'], env={}, text=True, timeout=5).strip()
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
      enabled: false
    retry_on_failure:
      enabled: false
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

            def send():
                session = requests.Session()
                session.trust_env = False
                provider = TracerProvider(resource=Resource({'service.name': 'workbench-synthetic'}))
                provider.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter(
                    endpoint=f'http://127.0.0.1:{port}/v1/traces', timeout=1, session=session)))
                try:
                    tracer = provider.get_tracer('workbench.synthetic.diagnosis')
                    with tracer.start_as_current_span('diagnostic_workflow', record_exception=False,
                                                      set_status_on_exception=False):
                        outcome = obs_diagnosis.inspect(message, tracer=tracer)
                    provider.force_flush()
                    return outcome
                finally:
                    provider.shutdown()

            actual = send()
            if actual != expected:
                raise ValueError('Diagnostic result changed')
            collector.terminate()
            collector.wait(timeout=5)
            collector = None
            count = len(received)
            after_stop = send()
            if after_stop != expected or len(received) != count:
                raise ValueError('Unexpected result after stop')

        spans = []
        for request in received:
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
        by_name = {span.name: span for span in spans}
        if len(spans) != 4 or set(by_name) != {'diagnostic_workflow', 'validate', 'select_rule', 'diagnose'}:
            raise ValueError('Expected four forwarded spans')
        root = by_name['diagnostic_workflow']
        if root.parent_span_id or any(by_name[n].parent_span_id != root.span_id or by_name[n].trace_id != root.trace_id
                                      for n in ('validate', 'select_rule', 'diagnose')):
            raise ValueError('Unexpected trace links')
        return {'synthetic': True, 'collector_version': version, 'transport': 'OTLP/HTTP protobuf',
                'forwarded_spans': len(spans),
                'tree': {'name': root.name, 'children': ['validate', 'select_rule', 'diagnose']},
                'span_attributes': 0, 'span_events': 0,
                'diagnosis': actual['diagnosis'],
                'after_collector_stop': {'diagnosis': after_stop['diagnosis'], 'additional_spans': 0},
                'note': 'Loopback Collector and test receiver. No external backend.'}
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
        sink_thread.join(timeout=2)


if __name__ == '__main__' and len(sys.argv) == 3:
    if sys.argv[1] == 'worker':
        print(json.dumps(worker(sys.argv[2])))
    elif sys.argv[1] == 'recovery':
        import obs_collector_recovery
        print(json.dumps(obs_collector_recovery.worker(sys.argv[2])))
    elif sys.argv[1] == 'restart':
        import obs_collector_restart
        print(json.dumps(obs_collector_restart.worker(sys.argv[2])))
