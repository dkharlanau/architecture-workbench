import unittest
from server import response


class OrderApiTests(unittest.TestCase):
    def test_health(self):
        self.assertEqual(response("/health"), (200, {"status": "ok"}))

    def test_order(self):
        self.assertEqual(response("/orders/1001"),
                         (200, {"id": "1001", "status": "confirmed"}))

    def test_missing(self):
        self.assertEqual(response("/orders/9999"),
                         (404, {"error": "not_found"}))
