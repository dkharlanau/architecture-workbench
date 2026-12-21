"""Synthetic example of a lost response and duplicate event delivery.

Each Store owns its SQLite connection. Ordering and confirmation are independent
transactions. A relay delivers pending outbox events; acknowledgement is a
separate action, so redelivery is expected. This is not a real message broker.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory


class Conflict(ValueError):
    """The same stable ID was reused for different business data."""


class OrderStore:
    def __init__(self, path: Path):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS orders (
                id TEXT PRIMARY KEY, quantity INTEGER NOT NULL CHECK(quantity > 0)
            );
            CREATE TABLE IF NOT EXISTS order_times (
                id TEXT PRIMARY KEY, committed_minute INTEGER NOT NULL CHECK(committed_minute >= 0)
            );
            CREATE TABLE IF NOT EXISTS outbox (
                id TEXT PRIMARY KEY, quantity INTEGER NOT NULL,
                sent INTEGER NOT NULL DEFAULT 0
            );
        """)

    def close(self):
        self.db.close()

    def create(self, order_id: str, quantity: int, *, reliable: bool = True,
               fail_before_commit: bool = False, committed_minute: int | None = None) -> bool:
        if not order_id or type(quantity) is not int or quantity <= 0:
            raise ValueError("Order ID and positive integer quantity required")
        if committed_minute is not None and (type(committed_minute) is not int or committed_minute < 0):
            raise ValueError("Use a nonnegative simulated commit minute")
        with self.db:
            existing = self.db.execute(
                "SELECT quantity FROM orders WHERE id=?", (order_id,)
            ).fetchone()
            if existing is not None:
                if existing[0] != quantity:
                    raise Conflict("Order ID reused with different quantity")
                return False
            self.db.execute("INSERT INTO orders VALUES (?, ?)", (order_id, quantity))
            if committed_minute is not None:
                self.db.execute("INSERT INTO order_times VALUES (?, ?)", (order_id, committed_minute))
            if reliable:
                self.db.execute(
                    "INSERT INTO outbox(id, quantity) VALUES (?, ?)", (order_id, quantity)
                )
            if fail_before_commit:
                raise RuntimeError("Simulated crash before transaction commit")
        return True

    def pending(self):
        return self.db.execute(
            "SELECT id, quantity FROM outbox WHERE sent=0 ORDER BY id"
        ).fetchall()

    def acknowledge(self, event_id: str):
        with self.db:
            self.db.execute("UPDATE outbox SET sent=1 WHERE id=?", (event_id,))

    def count(self):
        return self.db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]


class ConfirmationStore:
    def __init__(self, path: Path):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS confirmations (
                id TEXT PRIMARY KEY, quantity INTEGER NOT NULL
            );
        """)

    def close(self):
        self.db.close()

    def receive(self, event_id: str, quantity: int) -> bool:
        # The deduplication key and business effect are in the same transaction.
        with self.db:
            existing = self.db.execute(
                "SELECT quantity FROM confirmations WHERE id=?", (event_id,)
            ).fetchone()
            if existing is not None:
                if existing[0] != quantity:
                    raise Conflict("Event ID reused with different payload")
                return False
            self.db.execute(
                "INSERT INTO confirmations VALUES (?, ?)", (event_id, quantity)
            )
        return True

    def count(self):
        return self.db.execute("SELECT COUNT(*) FROM confirmations").fetchone()[0]


def relay(orders: OrderStore, confirmations: ConfirmationStore,
          *, lose_ack: bool = False) -> int:
    attempts = 0
    for event_id, quantity in orders.pending():
        confirmations.receive(event_id, quantity)
        attempts += 1
        if not lose_ack:
            orders.acknowledge(event_id)
    return attempts


def simulate(root: Path, reliable: bool) -> dict:
    orders = OrderStore(root / "orders.db")
    confirmations = ConfirmationStore(root / "confirmations.db")
    try:
        # Commit succeeded, but response and direct notification were lost.
        orders.create("order-1", 2, reliable=reliable)
        # Client retry uses the same external business ID.
        retry_created = orders.create("order-1", 2, reliable=reliable)
        before = confirmations.count()
        # Relay delivers, then crashes before recording the acknowledgement.
        first = relay(orders, confirmations, lose_ack=True)
        second = relay(orders, confirmations)
        return {
            "design": "outbox + idempotent consumer" if reliable else "direct notification",
            "orders": orders.count(),
            "confirmations_before_recovery": before,
            "confirmations_after_recovery": confirmations.count(),
            "client_retry_created_order": retry_created,
            "delivery_attempts": first + second,
            "pending_events": len(orders.pending()),
        }
    finally:
        orders.close()
        confirmations.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--design", choices=["direct", "reliable", "both"], default="both")
    args = parser.parse_args()
    for reliable in ([False, True] if args.design == "both" else [args.design == "reliable"]):
        with TemporaryDirectory() as directory:
            print(json.dumps(simulate(Path(directory), reliable), indent=2))


if __name__ == "__main__":
    main()
