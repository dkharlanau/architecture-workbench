"""LAB-010. Two feeds, one frozen pickup list and independent replay targets."""
from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3

pickup = runpy.run_path(str(Path(__file__).resolve().parents[1] / "pickup-recovery/lab.py"))
open_register = pickup["open_register"]
deliver = pickup["deliver"]
reconcile = pickup["reconcile"]


def capture(db, layout):
    """Install a row journal for this known source layout."""
    column = {1: "qty", 2: "box_count"}[layout]
    for operation in ("INSERT", "UPDATE"):
        db.execute(f"""CREATE TRIGGER log_{operation} AFTER {operation} ON source
                       BEGIN
                           INSERT INTO changes(layout, operation, id, state, amount)
                           VALUES ({layout}, '{operation}', NEW.id, NEW.state, NEW.{column});
                       END""")


def approve(db, key, units, version):
    # The trigger sees both changes. Only the approval creates a business event.
    body = {1: {"boxes": units}, 2: {"quantity": {"value": units, "unit": "box"}}}[version]
    with db:
        db.execute("INSERT INTO source VALUES (?, ?, 'draft')", (key, units))
        db.execute("UPDATE source SET state='approved' WHERE id=?", (key,))
        db.execute("INSERT INTO approvals(version, id, body) VALUES (?, ?, ?)",
                   (version, key, json.dumps(body)))


def history(path):
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE source(id TEXT PRIMARY KEY, qty INTEGER, state TEXT);
            CREATE TABLE changes(pos INTEGER PRIMARY KEY, layout INTEGER, operation TEXT,
                                 id TEXT, state TEXT, amount INTEGER);
            CREATE TABLE approvals(pos INTEGER PRIMARY KEY, version INTEGER, id TEXT UNIQUE,
                                   body TEXT);
        """)
        capture(db, 1)
        approve(db, "P1", 2, 1)
        approve(db, "P2", 4, 1)
        db.executescript("""
            DROP TRIGGER log_insert;
            DROP TRIGGER log_update;
            ALTER TABLE source RENAME COLUMN qty TO box_count;
        """)
        capture(db, 2)
        approve(db, "P3", 1, 2)
        # Read both cursors and the approved IDs in the same source snapshot.
        with db:
            db.execute("BEGIN")
            approved = dict(db.execute("SELECT id, box_count FROM source WHERE state='approved' ORDER BY id"))
            limits = {"events": db.execute("SELECT max(pos) FROM approvals").fetchone()[0],
                      "cdc": db.execute("SELECT max(pos) FROM changes").fetchone()[0]}
        approve(db, "P4", 8, 2)
        events = []
        for pos, version, key, body in db.execute("SELECT * FROM approvals ORDER BY pos"):
            events.append(dict(pos=pos, id=key, version=version, type="PickupApproved", body=json.loads(body)))
        changes = []
        for pos, layout, op, key, state, amount in db.execute("SELECT * FROM changes ORDER BY pos"):
            column = {1: "qty", 2: "box_count"}[layout]
            changes.append(dict(pos=pos, id=key, layout=layout, op=op, after={"state": state, column: amount}))
    return approved, limits, {"events": events, "cdc": changes}


def decode(feed, row, versions):
    """Normalize one supported approval to a positive number of boxes."""
    if feed == "events":
        version = row["version"]
        if type(version) is not int or version not in (1, 2) or version not in versions:
            raise ValueError("unsupported event version")
        if row["type"] != "PickupApproved":
            raise ValueError("unknown event")
        if version == 1:
            units = row["body"]["boxes"]
        else:
            quantity = row["body"]["quantity"]
            if quantity["unit"] != "box":
                raise ValueError("unexpected unit")
            units = quantity["value"]
    elif feed == "cdc":
        layout = row["layout"]
        if type(layout) is not int or layout not in (1, 2) or layout not in versions:
            raise ValueError("unsupported row layout")
        after = row["after"]
        if row["op"] == "INSERT" and after["state"] == "draft":
            return None
        if row["op"] != "UPDATE" or after["state"] != "approved":
            raise ValueError("unknown row transition")
        units = after[{1: "qty", 2: "box_count"}[layout]]
    else:
        raise ValueError("unknown feed")
    if type(units) is not int or units <= 0:
        raise ValueError("invalid box count")
    return units


def inspect(db, approved):
    saved = dict(db.execute("SELECT id, units FROM pickups ORDER BY id"))
    conflicts = dict(db.execute("SELECT id, owner FROM exceptions ORDER BY id"))
    for key in approved.keys() & saved.keys():
        if approved[key] != saved[key]:
            conflicts[key] = pickup["OWNER"]
    return {"saved": saved, "conflicts": conflicts,
            "gaps": sorted(approved.keys() - saved.keys()), "extra": sorted(saved.keys() - approved.keys())}


def replay(path, feed, rows, approved, through, versions=(1, 2), *, repair=False):
    """Rebuild a closed batch. Each call reopens the same target for that feed."""
    trace, held = [], set()
    with closing(open_register(path)) as db:
        for row in rows:
            key = row["id"]
            if row["pos"] > through:
                result = "later batch"
            elif key not in approved:
                result = "outside manifest"
            else:
                try:
                    units = decode(feed, row, versions)
                except (KeyError, TypeError, ValueError) as error:
                    held.add(key)
                    result = str(error) if isinstance(error, ValueError) else "invalid payload"
                else:
                    if units is None:
                        result = "draft"
                    elif units != approved[key]:
                        held.add(key)
                        result = "quantity mismatch"
                    else:
                        result = deliver(db, key, units)
            trace.append(dict(pos=row["pos"], id=key, result=result))
        before = inspect(db, approved)
        held.update(before["conflicts"])
        missing = sorted(set(before["gaps"]) - held)
        restored = {}
        if repair:
            restored = reconcile(db, {key: approved[key] for key in missing})
        return dict(trace=trace, held=sorted(held), missing=missing, before=before,
                    backfill=restored, after=inspect(db, approved))


def simulate(folder):
    approved, limits, feeds = history(folder / "source.db")
    reports = {}
    for name, records in feeds.items():
        # Lose one approval, even though the CDC draft survives. Redeliver P1.
        delivered = [r for r in records if r["id"] != "P2" or r.get("op") == "INSERT"]
        repeated = next(r for r in delivered if r["id"] == "P1" and r.get("op") != "INSERT")
        delivered.insert(delivered.index(repeated) + 1, repeated)
        args = (folder / (name + ".db"), name, delivered, approved, limits[name])
        reports[name] = dict(through=limits[name], records=records, delivered=[r["pos"] for r in delivered],
                             old=replay(*args, versions=(1,)),
                             mixed=replay(*args, repair=True),
                             restart=replay(*args, repair=True))
    return {"synthetic": True, "approved": approved, "feeds": reports}
