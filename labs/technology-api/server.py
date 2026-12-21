import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def response(path):
    if path == "/health":
        return 200, {"status": "ok"}
    if path == "/orders/1001":
        return 200, {"id": "1001", "status": "confirmed"}
    return 404, {"error": "not_found"}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        status, payload = response(self.path)
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        print("Order API: http://127.0.0.1:8765", flush=True)
        server.serve_forever()
