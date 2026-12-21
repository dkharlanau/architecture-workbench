"""Two independent writers, one synthetic packing request, one local effect per row."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier

WAIT_MS = 2000
PROBE_MS = 50
INSERT = "INSERT INTO tasks(request, units) VALUES ('R-17', ?)"


def connect(path, wait=WAIT_MS):
    return sqlite3.connect(path, timeout=wait / 1000, isolation_level=None)


def save(db, strategy, units):
    sql = INSERT
    if strategy == "guarded":
        sql += " ON CONFLICT(request) DO NOTHING"
    try:
        if db.execute(sql, (units,)).rowcount == 1:
            return "saved"
    except sqlite3.IntegrityError as error:
        if strategy == "unique" and "UNIQUE constraint failed" in str(error):
            return "key error"
        raise
    except sqlite3.OperationalError as error:
        if str(error) == "database is locked":
            return "busy"
        raise
    # Rows are immutable in this exercise. Only a skipped insert reaches this read.
    stored, = db.execute("SELECT units FROM tasks WHERE request='R-17'").fetchone()
    return "repeat" if units == stored else "conflict"


def race(path, strategy, inputs):
    with closing(connect(path)) as db:
        db.execute("CREATE TABLE tasks(request TEXT NOT NULL, units INTEGER NOT NULL)")
        if strategy != "plain":
            db.execute("CREATE UNIQUE INDEX one_task ON tasks(request)")

    gate = Barrier(2, timeout=10)

    def work(units):
        with closing(connect(path)) as db:
            seen = None
            if strategy != "guarded":
                seen, = db.execute("SELECT count(*) FROM tasks WHERE request='R-17'").fetchone()
            # Both workers reach the same point before either may write.
            gate.wait()
            return seen, "skipped" if seen else save(db, strategy, units)

    with ThreadPoolExecutor(max_workers=2) as pool:
        observations = list(pool.map(work, inputs))
    with closing(connect(path)) as db:
        saved = [r[0] for r in db.execute("SELECT units FROM tasks ORDER BY units")]
    return {"reads": [r for r, _ in observations], "results": [s for _, s in observations],
            "saved": saved}


def lock_probe(path):
    with closing(connect(path)) as holder, closing(connect(path, PROBE_MS)) as worker:
        holder.execute("CREATE TABLE tasks(request TEXT PRIMARY KEY, units INTEGER NOT NULL)")
        holder.execute("BEGIN IMMEDIATE")
        try:
            result = save(worker, "guarded", 2)
        finally:
            holder.rollback()
        rows, = worker.execute("SELECT count(*) FROM tasks").fetchone()
        return {"result": result, "rows": rows, "retries": 0}


def simulate(root: Path):
    cases = {}
    for name, inputs in (("equal", [2, 2]), ("different", [2, 5])):
        cases[name] = {"inputs": inputs}
        for strategy in ("plain", "unique", "guarded"):
            cases[name][strategy] = race(root / f"{name}-{strategy}.db", strategy, inputs)
    return {"sqlite": sqlite3.sqlite_version, "wait_ms": WAIT_MS, "probe_ms": PROBE_MS,
            "cases": cases, "lock": lock_probe(root / "lock.db")}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(simulate(Path(directory)), indent=2))
