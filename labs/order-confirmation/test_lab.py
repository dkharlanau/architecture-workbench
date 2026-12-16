import tempfile
import unittest
from pathlib import Path
from lab import Conflict, ConfirmationStore, OrderStore, relay, simulate


class OrderConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def stores(self):
        orders = OrderStore(self.root / "orders.db")
        confirmations = ConfirmationStore(self.root / "confirmations.db")
        self.addCleanup(orders.close)
        self.addCleanup(confirmations.close)
        return orders, confirmations

    def test_direct_notification_can_be_lost(self):
        result = simulate(self.root, False)
        self.assertEqual(result["orders"], 1)
        self.assertEqual(result["confirmations_after_recovery"], 0)

    def test_outbox_recovers_and_deduplicates_delivery(self):
        result = simulate(self.root, True)
        self.assertEqual(result["delivery_attempts"], 2)
        self.assertEqual(result["confirmations_after_recovery"], 1)
        self.assertEqual(result["pending_events"], 0)
        self.assertFalse(result["client_retry_created_order"])

    def test_order_and_outbox_rollback_together(self):
        orders, _ = self.stores()
        with self.assertRaises(RuntimeError):
            orders.create("o1", 1, fail_before_commit=True)
        self.assertEqual(orders.count(), 0)
        self.assertEqual(orders.pending(), [])

    def test_consumer_survives_restart_and_redelivery(self):
        orders, confirmations = self.stores()
        orders.create("o1", 2)
        relay(orders, confirmations, lose_ack=True)
        restarted = ConfirmationStore(self.root / "confirmations.db")
        self.addCleanup(restarted.close)
        self.assertEqual(relay(orders, restarted), 1)
        self.assertEqual(restarted.count(), 1)
        self.assertEqual(orders.pending(), [])

    def test_order_conflict_and_event_conflict_are_rejected(self):
        orders, confirmations = self.stores()
        orders.create("o1", 2)
        with self.assertRaises(Conflict):
            orders.create("o1", 3)
        confirmations.receive("o1", 2)
        with self.assertRaises(Conflict):
            confirmations.receive("o1", 3)
        self.assertEqual(orders.count(), 1)
        self.assertEqual(confirmations.count(), 1)

    def test_invalid_order(self):
        orders, _ = self.stores()
        for quantity in (0, -1, 1.5, True):
            with self.subTest(quantity=quantity), self.assertRaises(ValueError):
                orders.create("o1", quantity)
