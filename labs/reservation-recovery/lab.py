"""One cancellation, two independent ledgers and a restartable recovery case."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3

ORDER = "R-17"
OTHER = "R-18"
OPENING = 10
CENTS = 12000
UNITS = 2
STEPS = {"release": ("stock", "refund"), "refund": ("payments", "closed")}
OWNER = {"release": "Fulfilment lead", "refund": "Payments team", "closed": None}


@contextmanager
def transaction(folder, name):
    # A participant commits and closes before the coordinator records progress.
    with closing(sqlite3.connect(folder / (name + ".db"))) as db, db:
        yield db


def prepare(folder):
    folder.mkdir()
    for name, amount in (("payments", CENTS), ("stock", UNITS)):
        with transaction(folder, name) as db:
            db.execute("CREATE TABLE original (id TEXT PRIMARY KEY, amount INTEGER NOT NULL)")
            db.execute("CREATE TABLE reversal (id TEXT PRIMARY KEY, amount INTEGER NOT NULL)")
            db.execute("INSERT INTO original VALUES (?, ?)", (ORDER, amount))
    # Another order takes one unit before the carrier rejects R-17.
    with transaction(folder, "stock") as db:
        db.execute("INSERT INTO original VALUES (?, 1)", (OTHER,))
    with transaction(folder, "cases") as db:
        db.execute("CREATE TABLE recovery (id TEXT PRIMARY KEY, step TEXT, owner TEXT)")
        db.execute("INSERT INTO recovery VALUES (?, 'release', ?)", (ORDER, OWNER["release"]))


def reverse(folder, step, order=ORDER):
    """Only a full reversal of a known, immutable original is possible here."""
    with transaction(folder, STEPS[step][0]) as db:
        original = db.execute("SELECT amount FROM original WHERE id=?", (order,)).fetchone()
        if original is None:
            raise ValueError("Missing original")
        inserted = db.execute("INSERT INTO reversal VALUES (?, ?) ON CONFLICT(id) DO NOTHING",
                              (order, original[0])).rowcount
        if db.execute("SELECT amount FROM reversal WHERE id=?", (order,)).fetchone() != original:
            raise ValueError("Conflicting reversal")
    return "saved" if inserted else "already saved"


def case(folder):
    with transaction(folder, "cases") as db:
        return db.execute("SELECT step, owner FROM recovery WHERE id=?", (ORDER,)).fetchone()


def snapshot(folder):
    step, owner = case(folder)
    with transaction(folder, "stock") as db:
        held = dict(db.execute("SELECT id, o.amount - coalesce(r.amount,0) "
                               "FROM original o LEFT JOIN reversal r USING(id)"))
        releases = db.execute("SELECT count(*) FROM reversal WHERE id=?", (ORDER,)).fetchone()[0]
    with transaction(folder, "payments") as db:
        amount, refunds = db.execute(
            "SELECT o.amount - coalesce(r.amount,0), count(r.id) FROM original o "
            "LEFT JOIN reversal r USING(id) WHERE id=? GROUP BY o.id", (ORDER,)).fetchone()
    return dict(step=step, owner=owner, outstanding_cents=amount, available=OPENING-sum(held.values()),
                held=held, releases=releases, refunds=refunds)


def advance(folder, action=None, *, fail_refund=False, lose_reply=False):
    """An operator names an action. A saga resumes from the saved step."""
    step, _ = case(folder)
    if step == "closed":
        return "closed", "no work"
    if action is not None and action != step:
        raise ValueError("Check the pending step before acting")
    if step == "refund" and fail_refund:
        return step, "rejected before write"
    result = reverse(folder, step)
    if lose_reply:
        return step, "reply lost"
    following = STEPS[step][1]
    with transaction(folder, "cases") as db:
        db.execute("UPDATE recovery SET step=?, owner=? WHERE id=? AND step=?",
                   (following, OWNER[following], ORDER, step))
    return step, result


def run_saga(folder, **faults):
    """Stop on the first uncertain or rejected call. No automatic retry loop."""
    while case(folder)[0] != "closed":
        step, result = advance(folder, **faults)
        yield dict(actor="Coordinator", action=step, result=result, **snapshot(folder))
        if result not in ("saved", "already saved"):
            break


def simulate(folder: Path):
    reports, unattended = {}, {}
    for mode in ("manual", "saga"):
        path = folder / mode
        prepare(path)
        rows = [dict(actor="Carrier", action="dispatch", result="carrier refused", **snapshot(path))]

        def manual(action, **faults):
            step, result = advance(path, action, **faults)
            rows.append(dict(actor=OWNER[action], action=step, result=result, **snapshot(path)))

        if mode == "manual":
            unattended[mode] = snapshot(path)
            manual("release")
            manual("refund", fail_refund=True)
        else:
            rows.extend(run_saga(path, fail_refund=True))
            unattended[mode] = snapshot(path)

        # A late delivery reaches the stock participant directly.
        rows.append(dict(actor="Late delivery", action="release", result=reverse(path, "release"),
                         **snapshot(path)))
        # The payment service recovers. Its first successful reply is lost.
        if mode == "manual":
            manual("refund", lose_reply=True)
            manual("refund")
        else:
            rows.extend(run_saga(path, lose_reply=True))
            rows.extend(run_saga(path))
        reports[mode] = rows
    return dict(synthetic=True, order=ORDER, other=OTHER, opening=OPENING,
                before_intervention=unattended, runs=reports)
