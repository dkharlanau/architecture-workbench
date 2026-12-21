"""Reconcile a fixed warehouse export against a local pickup register."""
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

# One agreed quantity per pickup. The export is complete for this closed batch.
EXPORT = {"P1": 2, "P2": 4, "P3": 1}
OWNER = "Warehouse lead"


def open_register(path):
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS pickups (
            id TEXT PRIMARY KEY NOT NULL, units INTEGER NOT NULL CHECK(units > 0)
        );
        CREATE TABLE IF NOT EXISTS exceptions (
            id TEXT PRIMARY KEY NOT NULL, expected INTEGER NOT NULL,
            observed INTEGER NOT NULL, owner TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS decisions (
            id TEXT PRIMARY KEY NOT NULL, units INTEGER NOT NULL, actor TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS releases (
            id TEXT PRIMARY KEY NOT NULL, units INTEGER NOT NULL
        );
    """)
    return db


def deliver(db, key, units):
    """Write one local effect. Preserve the first value if a later one disagrees."""
    with db:
        added = db.execute("INSERT INTO pickups VALUES (?, ?) ON CONFLICT(id) DO NOTHING",
                           (key, units)).rowcount
        if added:
            return "created"
        observed, = db.execute("SELECT units FROM pickups WHERE id=?", (key,)).fetchone()
        if observed == units:
            return "repeat"
        db.execute("INSERT INTO exceptions VALUES (?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                   (key, units, observed, OWNER))
        return "conflict"


def reconcile(db, source):
    actual = dict(db.execute("SELECT id, units FROM pickups"))
    return {key: deliver(db, key, units) for key, units in source.items()
            if actual.get(key) != units}


def approve(db, key, role, units):
    """The role is a synthetic input. Only the approved export can set the quantity."""
    if role != OWNER:
        return "denied"
    if type(units) is not int or units != EXPORT.get(key):
        return "invalid"
    with db:
        added = db.execute("""
            INSERT OR IGNORE INTO decisions
            SELECT e.id, e.expected, e.owner FROM exceptions e JOIN pickups p USING(id)
            WHERE e.id=? AND e.owner=? AND e.expected=? AND e.observed=p.units
        """, (key, role, units)).rowcount
        if added:
            return "approved"
        return "already approved" if db.execute(
            "SELECT 1 FROM decisions WHERE id=?", (key,)).fetchone() else "invalid"


def release(db, key):
    """Check the closed batch and record the release in a single statement."""
    with db:
        added = db.execute("""
            INSERT OR IGNORE INTO releases
            SELECT p.id, :units FROM pickups p
            LEFT JOIN exceptions e USING(id) LEFT JOIN decisions d USING(id)
            WHERE p.id=:key AND (
                (e.id IS NULL AND p.units=:units) OR
                (e.expected=:units AND e.observed=p.units AND d.units=:units AND d.actor=e.owner)
            )
        """, {"key": key, "units": EXPORT.get(key)}).rowcount
        if added:
            return "released"
        return "already released" if db.execute(
            "SELECT 1 FROM releases WHERE id=?", (key,)).fetchone() else "held"


def release_demo(path):
    steps = []

    def record(action, result):
        count, = db.execute("SELECT COUNT(*) FROM releases WHERE id='P3'").fetchone()
        steps.append(dict(action=action, result=result, count=count))

    db = open_register(path)
    try:
        record("Try to release P3", release(db, "P3"))
        record("Approve as picker", approve(db, "P3", "Picker", 1))
        record("Approve one box as lead", approve(db, "P3", OWNER, 1))
        record("Release P3", release(db, "P3"))
    finally:
        db.close()
    db = open_register(path)
    try:
        reconcile(db, EXPORT)
        record("Restart and retry", release(db, "P3"))
        db.row_factory = sqlite3.Row
        history = db.execute("""
            SELECT e.expected, e.observed, d.actor AS approved_by, r.units AS released
            FROM exceptions e JOIN decisions d USING(id) JOIN releases r USING(id)
            WHERE e.id='P3'
        """).fetchone()
        return {"steps": steps, "history": dict(history)}
    finally:
        db.close()


def snapshot(db, source):
    actual = dict(db.execute("SELECT id, units FROM pickups"))
    return {
        "correct": sum(actual.get(k) == v for k, v in source.items()),
        "missing": sorted(source.keys() - actual.keys()),
        "conflicts": sorted(k for k in source.keys() & actual.keys() if actual[k] != source[k]),
        "exceptions": dict(db.execute("SELECT id, owner FROM exceptions WHERE id NOT IN (SELECT id FROM decisions)")),
    }


def simulate(root: Path):
    path = root / "pickups.db"
    db = open_register(path)
    try:
        deliver(db, "P1", 2)
        repeat = deliver(db, "P1", 2)
        # P2 never arrived. P3 arrived with a different quantity.
        deliver(db, "P3", 9)
        before = snapshot(db, EXPORT)
        first = reconcile(db, EXPORT)
        after = snapshot(db, EXPORT)
    finally:
        db.close()
    db = open_register(path)
    try:
        second = reconcile(db, EXPORT)
        report = {"duplicate": repeat, "before": before, "first_pass": first, "after": after,
                "second_pass": second, "restart": snapshot(db, EXPORT)}
    finally:
        db.close()

    report["release"] = release_demo(path)
    return report


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(simulate(Path(directory)), indent=2))
