from contextlib import closing
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lab import OrderStore, VERSIONS, load, rejection, request_schema, simulate, submit


class Contracts(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_matrix_checks_business_effects_in_both_directions(self):
        report = simulate(self.root)
        for client, expected in {"legacy": [201, 201, 422], "updated": [422, 201, 201],
                                 "null": [422]*3, "unknown": [422]*3, "zero": [422]*3}.items():
            for name, status in zip(VERSIONS, expected):
                with self.subTest(client=client, server=name):
                    row = report["servers"][name]["results"][client]
                    self.assertEqual(row["status"], status)
                    count = int(status == 201)
                    self.assertEqual((row["orders"], row["pending"]), (count, count))
        results = report["servers"]["required"]["results"]
        self.assertIn("Missing required field /channel", results["legacy"]["message"])

    def test_replay_keeps_the_original_quantity_and_intent(self):
        steps = simulate(self.root)["replay"]
        self.assertEqual([s["status"] for s in steps], [201, 422, 200, 409])
        self.assertTrue(all((s["orders"], s["pending"]) == (1, 1) for s in steps))
        with closing(OrderStore(self.root / "replay.db")) as store:
            self.assertEqual(store.pending(), [("O-17", 2)])
            self.assertEqual(store.db.execute("SELECT id, quantity FROM orders").fetchall(), [("O-17", 2)])

    def test_schema_change_drives_the_decision(self):
        document = load("optional.openapi.json")
        old = load("requests.json")["legacy"]
        self.assertIsNone(rejection(request_schema(document), old))
        request_schema(document)["required"].append("channel")
        self.assertIn("channel", rejection(request_schema(document), old))
        request_schema(document)["properties"]["orderId"]["pattern"] = "^O"
        with self.assertRaises(ValueError):
            request_schema(document)

    def test_boundary_values_and_invalid_bodies(self):
        schema = request_schema(load("optional.openapi.json"))
        for value in (None, [], {}, {"orderId": "", "quantity": 1}, {"orderId": "X", "quantity": 2, "x": 1}):
            self.assertIsNotNone(rejection(schema, value))
        for qty in (True, "2", 1.5, 0, 1000, None):
            self.assertIsNotNone(rejection(schema, {"orderId": "X", "quantity": qty}))
        for qty in (1, 2.0, 999):
            self.assertIsNone(rejection(schema, {"orderId": "X", "quantity": qty, "channel": "web"}))

    def test_loopback_post_across_schema_versions(self):
        # Exercise HTTP framing with tiny known fixtures. No persistent service or external traffic.
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                if self.path != "/orders":
                    return self.send_error(404)
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                status, message = submit(store, schema, payload)
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"message": message}).encode())

        requests = load("requests.json")
        sequence = [("optional", "legacy", 201), ("required", "legacy", 422),
                    ("required", "updated", 200), ("original", "updated", 422)]
        with closing(OrderStore(self.root / "http.db")) as store, HTTPServer(("127.0.0.1", 0), Handler) as server:
            server.timeout = 2
            for name, client, expected in sequence:
                schema = request_schema(load(name + ".openapi.json"))
                with closing(HTTPConnection(*server.server_address, timeout=2)) as connection:
                    connection.request("POST", "/orders", json.dumps(requests[client]),
                                       {"Content-Type": "application/json"})
                    server.handle_request()
                    response = connection.getresponse()
                    self.assertEqual(response.status, expected)
                    if expected == 422:
                        self.assertIn("/channel", json.load(response)["message"])
            self.assertEqual(store.pending(), [("O-17", 2)])
