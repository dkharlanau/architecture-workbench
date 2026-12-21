"""Compare order age with the time a pending intent has been visible to a watch."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from lab import ConfirmationStore, OrderStore, relay


def change(key, minute, state):
    return dict(minute=minute, order=key, state=state, owner="Order operations")


class PendingWatch:
    def __init__(self, threshold):
        if threshold <= 0:
            raise ValueError("The threshold must be positive.")
        self.threshold = threshold
        self.first_seen = {}
        self.active = set()
        self.minute = 0

    def observe(self, minute, pending):
        if minute < self.minute:
            raise ValueError("Time cannot move backwards.")
        self.minute = minute
        self.first_seen = {key: self.first_seen.get(key, minute) for key in pending}
        overdue = {key for key, start in self.first_seen.items() if minute - start >= self.threshold}
        changes = [change(key, minute, "open" if key in overdue else "cleared")
                   for key in sorted(overdue ^ self.active)]
        self.active = overdue
        return changes


class DurableWatch:
    """One policy per store, one delivery intent per order. Share the order transaction boundary."""
    def __init__(self, orders, clock, threshold):
        if clock not in ("commit", "seen") or type(threshold) is not int or threshold <= 0:
            raise ValueError("Choose commit or seen and a positive whole-minute threshold.")
        self.db = orders.db
        self.clock = clock
        self.threshold = threshold
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS watch_policy (
                id INTEGER PRIMARY KEY CHECK(id=1), clock TEXT, threshold INTEGER, last_scan INTEGER
            );
            CREATE TABLE IF NOT EXISTS watch_history (
                id TEXT PRIMARY KEY, first_seen INTEGER NOT NULL, start INTEGER NOT NULL,
                due INTEGER NOT NULL, opened INTEGER, cleared INTEGER
            );
        """)

    def scan(self, minute):
        if type(minute) is not int or minute < 0:
            raise ValueError("Use a nonnegative simulated scan minute.")
        changes = []
        # Reserve the writer before reading pending work. Another scan must see this one's decisions.
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            policy = db.execute("SELECT clock, threshold, last_scan FROM watch_policy").fetchone()
            if policy:
                if policy[:2] != (self.clock, self.threshold):
                    raise ValueError("A policy change needs a separate watch history.")
                if minute < policy[2]:
                    raise ValueError("Time cannot move backwards.")
                db.execute("UPDATE watch_policy SET last_scan=?", (minute,))
            else:
                db.execute("INSERT INTO watch_policy VALUES (1,?,?,?)", (self.clock, self.threshold, minute))
            pending = db.execute("""
                SELECT o.id, t.committed_minute FROM outbox o LEFT JOIN order_times t ON o.id=t.id
                WHERE o.sent=0 ORDER BY o.id
            """).fetchall()
            for key, committed in pending:
                if committed is not None and committed > minute:
                    raise ValueError("The order commit is in the future.")
                start = committed if self.clock == "commit" else minute
                if start is None:
                    raise ValueError("Missing commit minute. Do not infer it from the scan.")
                db.execute("""INSERT INTO watch_history(id,first_seen,start,due) VALUES (?,?,?,?)
                              ON CONFLICT(id) DO NOTHING""", (key, minute, start, start + self.threshold))
                opened = db.execute("""UPDATE watch_history SET opened=?
                                       WHERE id=? AND opened IS NULL AND due<=?""", (minute, key, minute))
                if opened.rowcount:
                    changes.append(change(key, minute, "open"))
            # Only a recorded acknowledgement can clear an incident.
            recovered = db.execute("""
                SELECT h.id FROM watch_history h JOIN outbox o ON o.id=h.id
                WHERE h.opened IS NOT NULL AND h.cleared IS NULL AND o.sent=1 ORDER BY h.id
            """).fetchall()
            for (key,) in recovered:
                db.execute("UPDATE watch_history SET cleared=? WHERE id=?", (minute, key))
                changes.append(change(key, minute, "cleared"))
        return changes

    def history(self):
        rows = self.db.execute("SELECT id,first_seen,start,due,opened,cleared FROM watch_history ORDER BY id")
        return [dict(zip(("order","first_seen","start","due","opened","cleared"), row)) for row in rows]


def simulate_watch():
    with TemporaryDirectory() as tmp:
        orders = OrderStore(Path(tmp) / "orders.db")
        confirmations = ConfirmationStore(Path(tmp) / "confirmations.db")
        watch = PendingWatch(5)
        changes = []
        timeline = []

        def observe(minute):
            changes.extend(watch.observe(minute, [key for key, _ in orders.pending()]))
            timeline.append({"minute": minute, "pending": len(orders.pending()),
                             "confirmations": confirmations.count(), "alerts": len(watch.active)})

        try:
            orders.create("healthy", 1)
            relay(orders, confirmations)
            orders.create("waiting", 1)
            observe(0)
            observe(4)
            observe(5)
            relay(orders, confirmations, lose_ack=True)
            observe(6)
            relay(orders, confirmations)
            observe(7)
            return {"changes": changes, "timeline": timeline, "orders": orders.count(),
                    "confirmations": confirmations.count(), "pending": orders.pending()}
        finally:
            confirmations.close()
            orders.close()


if __name__ == "__main__":
    print(json.dumps(simulate_watch(), indent=2))
