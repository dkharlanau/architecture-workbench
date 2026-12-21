import importlib.util
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
try:
    AVAILABLE = bool(importlib.util.find_spec('opentelemetry.proto.collector.trace.v1.trace_service_pb2')
                     and importlib.util.find_spec('requests'))
except ModuleNotFoundError:
    AVAILABLE = False


@unittest.skipUnless(AVAILABLE, 'optional OTLP protobuf and requests required')
class FaultGateTest(unittest.TestCase):
    def test_rejects_unexpected_data_and_retries_synthetic_request(self):
        import requests
        from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
        from obs_backend_recovery import FaultGate

        received = []
        class Backend(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_POST(self):
                received.append(self.rfile.read(int(self.headers['Content-Length'])))
                self.send_response(200)
                self.send_header('Content-Length', '0')
                self.end_headers()

        server = ThreadingHTTPServer(('127.0.0.1', 0), Backend)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        gate = FaultGate(server.server_address[1])
        session = requests.Session()
        session.trust_env = False
        try:
            request = ExportTraceServiceRequest()
            resource = request.resource_spans.add()
            attr = resource.resource.attributes.add()
            attr.key, attr.value.string_value = 'service.name', 'workbench-synthetic'
            scope = resource.scope_spans.add()
            scope.scope.name = 'workbench.synthetic.diagnosis'
            span = scope.spans.add()
            span.name, span.trace_id, span.span_id = 'diagnose', b't' * 16, b's' * 8
            url = f'http://127.0.0.1:{gate.port}/v1/traces'
            span.status.message = 'PRIVATE_SECRET'
            self.assertEqual(session.post(url, data=request.SerializeToString(), timeout=2).status_code, 400)
            self.assertEqual(received, [])
            span.status.message = ''
            payload = request.SerializeToString()
            self.assertEqual(session.post(url, data=payload, timeout=2).status_code, 503)
            self.assertTrue(gate.failed.wait(1))
            self.assertEqual(gate.snapshot(), ([b's' * 8], []))
            gate.allow.set()
            self.assertEqual(session.post(url, data=payload, timeout=2).status_code, 200)
            self.assertEqual(received, [payload])
            self.assertEqual(gate.snapshot(), ([b's' * 8], [b's' * 8]))
        finally:
            session.close()
            gate.close()
            server.shutdown()
            server.server_close()
            thread.join()
