"""Two ways to find an approved return after a stop. All times are simulated."""
from contextlib import closing
import sqlite3

# A single closed batch. Both approvals commit at minute zero.
RETURNS = [("R1", "O7", 1200), ("R2", "O7", 800)]


def approve(db, relay):
    db.executescript("""
        CREATE TABLE approvals (id TEXT PRIMARY KEY, order_id TEXT, cents INTEGER);
        CREATE TABLE outbox (id TEXT PRIMARY KEY REFERENCES approvals);
    """)
    with db:
        db.executemany("INSERT INTO approvals VALUES (?,?,?)", RETURNS)
        if relay:
            db.execute("INSERT INTO outbox SELECT id FROM approvals")


def pending(db, ledger, relay):
    if relay:
        return db.execute("SELECT * FROM approvals JOIN outbox USING(id) ORDER BY id").fetchall()
    # Reconcile immutable approvals with a separate local credit ledger.
    actual = {key: (order, cents) for key, order, cents in
              ledger.execute("SELECT id, order_id, cents FROM credits")}
    missing = []
    for key, order, cents in db.execute("SELECT * FROM approvals ORDER BY id"):
        if key not in actual:
            missing.append((key, order, cents))
        elif actual[key] != (order, cents):
            raise ValueError(f"Disputed credit {key}")
    return missing


def create_ledger(ledger):
    ledger.execute("""CREATE TABLE IF NOT EXISTS credits (
        id TEXT PRIMARY KEY, order_id TEXT, cents INTEGER, minute INTEGER)""")


def credit(ledger, item, minute):
    with ledger:
        saved = ledger.execute("INSERT INTO credits VALUES (?,?,?,?) ON CONFLICT(id) DO NOTHING",
                               (*item, minute))
        if saved.rowcount:
            return "saved"
        original = ledger.execute("SELECT order_id, cents FROM credits WHERE id=?", (item[0],)).fetchone()
        return "repeat" if original == item[1:] else "conflict"


def run(root, relay, start, processing, due):
    root.mkdir()
    source, target = root / "source.db", root / "ledger.db"
    with closing(sqlite3.connect(source)) as db:
        approve(db, relay)
    # Stop after approval, before calling the ledger. Reopen the source.
    finish = start + processing
    with closing(sqlite3.connect(source)) as db, closing(sqlite3.connect(target)) as ledger:
        create_ledger(ledger)
        batch = pending(db, ledger, relay)
        first = [credit(ledger, item, finish) for item in batch]
    # The sender still has the batch but lost the reply. Restart the receiver.
    with closing(sqlite3.connect(source)) as db, closing(sqlite3.connect(target)) as ledger:
        again = [credit(ledger, item, finish + 1) for item in batch]
        if relay:
            with db:
                db.executemany("DELETE FROM outbox WHERE id=?", [(item[0],) for item in batch])
        changed = credit(ledger, ("R2", "O7", 900), finish + 2)
        remaining = pending(db, ledger, relay)
        ledger.row_factory = sqlite3.Row
        entries = [dict(row) for row in ledger.execute("SELECT * FROM credits ORDER BY id")]
        return {
            "blocks": ["PAT-001" if relay else "PAT-003", "PAT-002"],
            "started": start, "first": first, "retry": again, "changed_amount": changed,
            "remaining": len(remaining), "entries": entries,
            "on_time": sum(entry["minute"] <= due for entry in entries),
            "cents": sum(entry["cents"] for entry in entries)
        }


def simulate(root, clock):
    return {
        "due": clock["due"], "approved": len(RETURNS),
        "paths": {name: run(root / name, relay, clock["starts"][key], clock["processing"], clock["due"])
                  for name, relay, key in [("relay", True, "PAT-001"), ("scan", False, "PAT-003")]}
    }
