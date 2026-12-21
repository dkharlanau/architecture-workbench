"""Synthetic order/confirmation trace across two local processes using OTLP."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent


def run_demo(*, break_context=False):
    try:
        available = importlib.util.find_spec('opentelemetry.sdk.trace') and importlib.util.find_spec(
            'opentelemetry.exporter.otlp.proto.http.trace_exporter')
    except ModuleNotFoundError:
        available = False
    if not available:
        raise ValueError('Install opentelemetry-sdk and opentelemetry-exporter-otlp-proto-http 1.46.2')
    try:
        result = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()),
                                 'experiment', 'broken' if break_context else 'normal'],
                                env={}, capture_output=True, text=True, timeout=25)
    except subprocess.TimeoutExpired:
        raise ValueError('Local integration trace experiment timed out') from None
    if result.returncode:
        raise ValueError('Local integration trace experiment failed')
    return json.loads(result.stdout)


def order_lab():
    spec = importlib.util.spec_from_file_location('synthetic_order_lab', ROOT / 'labs/order-confirmation/lab.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def provider(endpoint, service):
    parsed = urlsplit(endpoint)
    if (parsed.scheme != 'http' or parsed.hostname != '127.0.0.1' or parsed.port is None
            or parsed.netloc != f'127.0.0.1:{parsed.port}' or parsed.path != '/v1/traces'
            or parsed.query or parsed.fragment):
        raise ValueError('Only the local synthetic receiver is supported')
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    import requests
    session = requests.Session()
    session.trust_env = False
    tracer_provider = TracerProvider(resource=Resource({'service.name': service}))
    tracer_provider.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter(endpoint=endpoint, timeout=2, session=session)))
    return tracer_provider


def mock_diagnosis():
    """Return an offline, fixed recommendation for an unknown delivery outcome."""
    return {'cause': 'unknown', 'action': 'check_ledger'}


def confirmation_worker(endpoint, folder):
    from opentelemetry import trace
    from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
    carrier = json.loads(sys.stdin.read(1024))
    if not isinstance(carrier, dict) or set(carrier) != {'traceparent'}:
        raise ValueError('Invalid context')
    context = TraceContextTextMapPropagator().extract(carrier)
    if not trace.get_current_span(context).get_span_context().is_valid:
        raise ValueError('Invalid context')
    tracer_provider = provider(endpoint, 'workbench-confirmation')
    store = order_lab().ConfirmationStore(Path(folder) / 'confirmations.sqlite3')
    try:
        tracer = tracer_provider.get_tracer('workbench.synthetic.integration')
        with tracer.start_as_current_span('confirmation_receive', context=context,
                                          record_exception=False, set_status_on_exception=False):
            created = store.receive('synthetic-order', 2)
    finally:
        store.close()
        tracer_provider.shutdown()
    print(json.dumps({'created': created}))


def experiment(*, break_context=False, reject=False):
    from contextlib import closing
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import sqlite3
    import tempfile
    from threading import Thread
    from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest, ExportTraceServiceResponse

    received, requests_seen = [], []
    class Receiver(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            try:
                size = int(self.headers.get('Content-Length', '0'))
                permitted = {'host', 'user-agent', 'accept-encoding', 'accept', 'connection',
                             'content-type', 'content-length'}
                if (self.path != '/v1/traces' or not 0 < size <= 131072
                        or set(k.lower() for k in self.headers) - permitted):
                    raise ValueError('Invalid request')
                requests_seen.append(self.path)
                if reject:
                    self.rfile.read(size)
                    self.send_response(400)
                    self.end_headers()
                    return
                message = ExportTraceServiceRequest()
                message.ParseFromString(self.rfile.read(size))
                received.append(message)
                body = ExportTraceServiceResponse().SerializeToString()
                self.send_response(200)
                self.send_header('Content-Type', 'application/x-protobuf')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception:
                self.send_response(400)
                self.end_headers()

    server = ThreadingHTTPServer(('127.0.0.1', 0), Receiver)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    endpoint = f'http://127.0.0.1:{server.server_port}/v1/traces'
    tracer_provider = provider(endpoint, 'workbench-order')
    try:
        with tempfile.TemporaryDirectory(prefix='workbench-integration-') as directory:
            root = Path(directory)
            orders = order_lab().OrderStore(root / 'orders.sqlite3')
            def deliver(discard_reply):
                carrier = {}
                TraceContextTextMapPropagator().inject(carrier)
                if break_context:
                    carrier['traceparent'] = 'invalid'
                process = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()),
                                          'confirmation', endpoint, str(root)],
                                         input=json.dumps(carrier), text=True, env={}, timeout=8,
                                         stdout=subprocess.DEVNULL if discard_reply else subprocess.PIPE,
                                         stderr=subprocess.DEVNULL)
                if process.returncode:
                    raise ValueError('Synthetic confirmation process failed')
                return None if discard_reply else json.loads(process.stdout)['created']

            def confirmation_count():
                with closing(sqlite3.connect((root / 'confirmations.sqlite3').as_uri() + '?mode=ro', uri=True)) as db:
                    return db.execute('SELECT count(*) FROM confirmations').fetchone()[0]

            try:
                tracer = tracer_provider.get_tracer('workbench.synthetic.integration')
                with tracer.start_as_current_span('integration_workflow', record_exception=False, set_status_on_exception=False):
                    with tracer.start_as_current_span('create_order', record_exception=False, set_status_on_exception=False):
                        orders.create('synthetic-order', 2)
                    with tracer.start_as_current_span('first_delivery', record_exception=False, set_status_on_exception=False):
                        deliver(True)  # Deliberately discard the subprocess reply after it commits.
                    with tracer.start_as_current_span('mock_diagnosis', record_exception=False, set_status_on_exception=False):
                        diagnosis = mock_diagnosis()
                    with tracer.start_as_current_span('check_ledger', record_exception=False, set_status_on_exception=False):
                        first_count = confirmation_count()
                    with tracer.start_as_current_span('retry_delivery', record_exception=False, set_status_on_exception=False):
                        retry_created = deliver(False)
                    with tracer.start_as_current_span('acknowledge', record_exception=False, set_status_on_exception=False):
                        orders.acknowledge('synthetic-order')
                    final = {'orders': orders.count(), 'confirmations': confirmation_count(), 'pending': len(orders.pending())}
                tracer_provider.force_flush()
            finally:
                orders.close()
    finally:
        tracer_provider.shutdown()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    if first_count != 1 or retry_created is not False or final != {'orders': 1, 'confirmations': 1, 'pending': 0}:
        raise ValueError('Unexpected synthetic business state')
    if reject:
        if received or len(requests_seen) != 9:
            raise ValueError('Unexpected rejection results')
        return {'receiver': 'rejected', 'export_requests': len(requests_seen), 'accepted_spans': 0,
                'cross_process_parents_verified': None, 'after_first': {'confirmations': first_count},
                'retry': {'created_confirmation': retry_created}, 'final': final, 'diagnosis': diagnosis}

    spans = []
    for request in received:
        for resource in request.resource_spans:
            attrs = [(item.key, item.value.string_value) for item in resource.resource.attributes]
            if attrs not in [[('service.name', 'workbench-order')], [('service.name', 'workbench-confirmation')]]:
                raise ValueError('Unexpected resource attributes')
            for scope in resource.scope_spans:
                if scope.scope.name != 'workbench.synthetic.integration':
                    raise ValueError('Unexpected scope')
                for span in scope.spans:
                    if span.attributes or span.events or span.links:
                        raise ValueError('Unexpected span content')
                    spans.append((attrs[0][1], span))
    names = ['integration_workflow', 'create_order', 'first_delivery', 'mock_diagnosis',
             'check_ledger', 'retry_delivery', 'acknowledge']
    by_name = {name: [span for service, span in spans if span.name == name and service == 'workbench-order']
               for name in names}
    children = [span for service, span in spans if service == 'workbench-confirmation' and span.name == 'confirmation_receive']
    if len(spans) != 9 or any(len(rows) != 1 for rows in by_name.values()) or len(children) != 2:
        raise ValueError('Unexpected span count')
    root_span = by_name['integration_workflow'][0]
    if (root_span.parent_span_id or any(span.trace_id != root_span.trace_id for _, span in spans)
            or any(by_name[name][0].parent_span_id != root_span.span_id for name in names[1:])
            or {span.parent_span_id for span in children} !=
               {by_name['first_delivery'][0].span_id, by_name['retry_delivery'][0].span_id}):
        raise ValueError('Invalid cross-process trace')
    return {'synthetic': True, 'transport': 'OTLP/HTTP protobuf over loopback',
            'trace': {'spans': len(spans), 'cross_process_parents_verified': True, 'span_attributes': 0,
                      'span_events': 0, 'services': ['workbench-order', 'workbench-confirmation']},
            'first_reply': 'deliberately discarded after subprocess completion',
            'diagnosis': diagnosis, 'after_first': {'confirmations': first_count},
            'retry': {'created_confirmation': retry_created}, 'final': final,
            'note': ('Synthetic local subprocesses and SQLite stores; a deterministic mock recommends a ledger check. '
                     'No real model, broker, SAP system or external backend was used.')}


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'experiment' and sys.argv[2] in {'normal', 'broken'}:
        result = experiment(break_context=sys.argv[2] == 'broken')
        rejected = experiment(reject=True)
        rejected['business_state_unchanged'] = all(rejected[key] == result[key] for key in ('after_first', 'retry', 'final'))
        rejected['diagnosis_unchanged'] = rejected['diagnosis'] == result['diagnosis']
        if not rejected['business_state_unchanged'] or not rejected['diagnosis_unchanged']:
            raise ValueError('Business results changed under telemetry rejection')
        result['telemetry_failure_drill'] = rejected
        print(json.dumps(result))
    elif len(sys.argv) == 4 and sys.argv[1] == 'confirmation':
        confirmation_worker(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit('Run workbench obs integration-trace-demo')
