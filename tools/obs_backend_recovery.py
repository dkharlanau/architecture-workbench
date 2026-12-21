"""A loopback-only, synthetic OTLP fault gate for the Jaeger experiment."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading

import requests
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest


class FaultGate:
    def __init__(self, backend_port):
        self.allow = threading.Event()
        self.failed = threading.Event()
        self._lock = threading.Lock()
        self._rejected = []
        self._forwarded = []
        gate = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def respond(self, status, body=b''):
                self.send_response(status)
                self.send_header('Content-Type', 'application/x-protobuf')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                try:
                    size = int(self.headers.get('Content-Length', '0'))
                    if self.path != '/v1/traces' or not 0 < size <= 1000000:
                        raise ValueError('Invalid request')
                    body = self.rfile.read(size)
                    request = ExportTraceServiceRequest.FromString(body)
                    request.DiscardUnknownFields()
                    ids = []
                    for resource in request.resource_spans:
                        attrs = resource.resource.attributes
                        if (resource.schema_url or len(attrs) != 1 or attrs[0].key != 'service.name'
                                or attrs[0].value.string_value != 'workbench-synthetic'):
                            raise ValueError('Unexpected resource')
                        for scope in resource.scope_spans:
                            if (scope.schema_url or scope.scope.name != 'workbench.synthetic.diagnosis'
                                    or scope.scope.version or scope.scope.attributes):
                                raise ValueError('Unexpected scope')
                            for span in scope.spans:
                                if (span.name not in {'diagnostic_workflow', 'validate', 'select_rule', 'diagnose'}
                                        or span.attributes or span.events or span.links or span.trace_state
                                        or span.status.message
                                        or len(span.span_id) != 8 or len(span.trace_id) != 16):
                                    raise ValueError('Unexpected span')
                                ids.append(span.span_id)
                    if not ids:
                        raise ValueError('Empty request')
                    body = request.SerializeToString()
                except Exception:
                    self.respond(400)
                    return
                if not gate.allow.is_set():
                    with gate._lock:
                        gate._rejected.extend(ids)
                    self.respond(503)
                    gate.failed.set()
                    return
                try:
                    with requests.Session() as session:
                        session.trust_env = False
                        response = session.post(f'http://127.0.0.1:{backend_port}/v1/traces', data=body,
                                                headers={'Content-Type': 'application/x-protobuf'}, timeout=1)
                    if 200 <= response.status_code < 300:
                        with gate._lock:
                            gate._forwarded.extend(ids)
                    self.respond(response.status_code, response.content)
                except requests.RequestException:
                    self.respond(503)

        self._server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self._server.daemon_threads = True
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def snapshot(self):
        with self._lock:
            return list(self._rejected), list(self._forwarded)

    def close(self):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join()
