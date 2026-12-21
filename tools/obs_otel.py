"""Opt-in local OTLP/HTTP transport experiment. No remote exporter."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys


def run_demo():
    try:
        available = importlib.util.find_spec('opentelemetry.sdk.trace') and importlib.util.find_spec(
            'opentelemetry.exporter.otlp.proto.http.trace_exporter')
    except ModuleNotFoundError:
        available = False
    if not available:
        raise ValueError('Install opentelemetry-sdk and opentelemetry-exporter-otlp-proto-http 1.46.2')
    # The SDK reads exporter headers and other settings from the environment.
    # Start with an empty environment so it cannot forward unrelated values.
    try:
        proc = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), 'worker'],
                              env={}, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired as exc:
        raise ValueError('Local OpenTelemetry experiment timed out') from exc
    if proc.returncode:
        raise ValueError('Local OpenTelemetry experiment failed')
    return json.loads(proc.stdout)


def worker():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
        ExportTraceServiceRequest, ExportTraceServiceResponse)
    import requests
    import obs_diagnosis

    message = {'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'up'}
    expected = obs_diagnosis.inspect(message)

    def experiment(reject):
        received, requests_seen = [], []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                requests_seen.append(self.path)
                size = int(self.headers.get('Content-Length', '0'))
                body = self.rfile.read(size)
                allowed_headers = {'host', 'user-agent', 'accept-encoding', 'accept', 'connection',
                                   'content-type', 'content-length'}
                if set(k.lower() for k in self.headers) - allowed_headers:
                    self.send_response(400)
                    self.end_headers()
                    return
                if reject:
                    self.send_response(400)
                    self.end_headers()
                    return
                request = ExportTraceServiceRequest()
                request.ParseFromString(body)
                received.append(request)
                result = ExportTraceServiceResponse().SerializeToString()
                self.send_response(200)
                self.send_header('Content-Type', 'application/x-protobuf')
                self.send_header('Content-Length', str(len(result)))
                self.end_headers()
                self.wfile.write(result)

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        provider = TracerProvider(resource=Resource({'service.name': 'workbench-synthetic'}))
        session = requests.Session()
        session.trust_env = False
        exporter = OTLPSpanExporter(endpoint=f'http://127.0.0.1:{server.server_port}/v1/traces',
                                    timeout=1, session=session)
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        try:
            tracer = provider.get_tracer('workbench.synthetic.diagnosis')
            with tracer.start_as_current_span('diagnostic_workflow', record_exception=False, set_status_on_exception=False):
                result = obs_diagnosis.inspect(message, tracer=tracer)
            provider.force_flush()
        finally:
            provider.shutdown()
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
        if result != expected or requests_seen != ['/v1/traces'] * 4:
            raise ValueError('Unexpected workflow or receiver count')
        if reject:
            return {'diagnosis': result['diagnosis'], 'requests': len(requests_seen),
                    'accepted_spans': 0, 'receiver': 'rejected'}
        spans = []
        for request in received:
            for resource in request.resource_spans:
                attrs = [(a.key, a.value.string_value) for a in resource.resource.attributes]
                if attrs != [('service.name', 'workbench-synthetic')]:
                    raise ValueError('Unexpected resource attributes')
                for scope in resource.scope_spans:
                    if scope.scope.name != 'workbench.synthetic.diagnosis':
                        raise ValueError('Unexpected instrumentation scope')
                    for span in scope.spans:
                        if span.attributes or span.events or span.links:
                            raise ValueError('Unexpected span content')
                        spans.append(span)
        by_name = {span.name: span for span in spans}
        if len(spans) != 4 or set(by_name) != {'diagnostic_workflow', 'validate', 'select_rule', 'diagnose'}:
            raise ValueError('Unexpected spans')
        root = by_name['diagnostic_workflow']
        if root.parent_span_id or any(by_name[n].parent_span_id != root.span_id
                                     or by_name[n].trace_id != root.trace_id
                                     for n in ('validate', 'select_rule', 'diagnose')):
            raise ValueError('Unexpected parent links')
        return {'diagnosis': result['diagnosis'], 'requests': len(requests_seen),
                'accepted_spans': len(spans), 'receiver': 'accepted',
                'tree': {'name': root.name, 'children': ['validate', 'select_rule', 'diagnose']},
                'span_attributes': 0, 'span_events': 0,
                'resource': {'service.name': 'workbench-synthetic'}}

    return {'synthetic': True, 'transport': 'OTLP/HTTP protobuf over loopback',
            'accepted': experiment(False), 'rejected': experiment(True),
            'note': 'Temporary local receiver. No Collector or external backend.'}


if __name__ == '__main__' and sys.argv[1:] == ['worker']:
    print(json.dumps(worker()))
