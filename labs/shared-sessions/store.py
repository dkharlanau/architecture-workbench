"""Single-host storage probe. Synthetic requests in, receipt and saved history out."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

CONTRACT = json.loads(Path(__file__).with_name("contract.json").read_text())


def execute(db, request):
    room = request["room"]
    if room not in ("orders", "other"):
        raise ValueError("Unknown room")
    operation = "read"
    with db:
        if set(request) != {"room"}:
            base, key, plan = request["base"], request["request"], request["plan"]
            if (set(request) != {"room", "base", "request", "plan"} or type(base) is not int
                    or not 0 <= base <= 100 or key not in ("a1", "b1", "b2") or plan not in CONTRACT["plans"]):
                raise ValueError("Invalid synthetic edit")
            written = db.execute(CONTRACT["save"], (room, base, key, plan)).rowcount
        history = [dict(row) for row in db.execute(CONTRACT["history"], (room,))]
        if set(request) != {"room"}:
            previous = next((row for row in history if row["request_id"] == key), None)
            if written:
                operation = "saved"
            elif previous is None:
                operation = "stale"
            elif previous["plan"] == plan and previous["revision"] == base + 1:
                operation = "repeat"
            else:
                operation = "conflict"
    return dict(result=operation, history=history)


def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute(CONTRACT["schema"])
    return db


if __name__ == "__main__":
    with closing(connect(sys.argv[1])) as db:
        print(json.dumps([execute(db, request) for request in json.load(sys.stdin)]))
