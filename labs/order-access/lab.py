"""Synthetic access decisions for one order service. No credentials in the default run."""
from contextlib import closing
import sqlite3

# The API owns this directory. A client cannot choose its role or site in a request.
CLIENTS = {"sales": ("Reader", "North"), "dispatch": ("Releaser", "North")}
ACTIONS = {"Reader": "read", "Releaser": "release"}
ORDERS = {
    "R17": {"site": "North", "state": "ready"},
    "R18": {"site": "South", "state": "ready"},
    "R19": {"site": "North", "state": "held"},
}


def profile(label, peer="dispatch", client="dispatch", scope="orders.release", token="valid"):
    return dict(label=label, peer=peer, client=client, scope=scope, token=token)


CASES = {
    "wide": profile("Sales with both scopes", "sales", "sales", "orders.read orders.release"),
    "sales": profile("Sales", "sales", "sales", "orders.read"),
    "dispatch": profile("Dispatch"),
    "narrow": profile("Dispatch with read scope only", scope="orders.read"),
    "missing": profile("No client certificate", peer=None),
    "mismatch": profile("Sales with the Dispatch token", peer="sales"),
    "expired": profile("Expired token", token="expired"),
    "audience": profile("Token for the billing API", token="wrong audience"),
    "issuer": profile("Unexpected issuer", token="wrong issuer"),
    "signature": profile("Unknown signing key", token="untrusted signature"),
    "type": profile("Wrong token type", token="wrong type"),
    "unbound": profile("No certificate binding", token="missing binding"),
}


def decide(peer, client, scope, action, site):
    """Use authenticated inputs only. None means a check failed or evidence was absent."""
    if not peer:
        return "transport"
    if not client:
        return "token"
    if peer != client:
        return "binding"
    if client not in CLIENTS:
        return "identity"
    role, home = CLIENTS[client]
    if ACTIONS[role] != action:
        return "role"
    if not isinstance(scope, str) or "orders." + action not in scope.split(" "):
        return "scope"
    return "allow" if site == home else "site"


def fixture(case):
    # The offline exercise assumes verification outcomes. verify.py measures them separately.
    return case["peer"], case["client"] if case["token"] == "valid" else None, case["scope"]


def apply(db, trial, verified, action):
    """Read the site from the protected record. Recheck site and state at the write."""
    site, = db.execute("SELECT site FROM orders WHERE trial=?", (trial,)).fetchone()
    decision = decide(*verified, action, site)
    writes = 0
    if decision == "allow" and action == "release":
        writes = db.execute("UPDATE orders SET state='released' "
                            "WHERE trial=? AND site=? AND state='ready'", (trial, site)).rowcount
        if not writes:
            decision = "state"
    return dict(decision=decision, writes=writes)


def simulate(folder, identities=None):
    """Give every trial a separate copy so earlier releases cannot influence later cases."""
    path = folder / "orders.sqlite3"
    runs = []
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE orders(trial INTEGER PRIMARY KEY, site TEXT, state TEXT)")
        for key, case in CASES.items():
            verified = fixture(case) if identities is None else identities[key]
            for order, record in ORDERS.items():
                for action in ("read", "release"):
                    trial = len(runs)
                    db.execute("INSERT INTO orders VALUES (?,?,?)", (trial, record["site"], record["state"]))
                    runs.append(dict(case=key, order=order, action=action, **apply(db, trial, verified, action)))
                    if (key, order, action) == ("dispatch", "R17", "release"):
                        repeat_id = trial
                        dispatch = verified
    with closing(sqlite3.connect(path)) as db, db:
        for row, (state,) in zip(runs, db.execute("SELECT state FROM orders ORDER BY trial"), strict=True):
            row["after"] = state
        repeat = apply(db, repeat_id, dispatch, "release")
    with closing(sqlite3.connect(path)) as db:
        repeat["after"], = db.execute("SELECT state FROM orders WHERE trial=?", (repeat_id,)).fetchone()
    return dict(synthetic=True, verification="fixtures" if identities is None else "TLS and JWT",
                cases=CASES, clients=CLIENTS, actions=ACTIONS, orders=ORDERS, runs=runs, repeat=repeat)
