"""Use the same requests for a host process, a disposable container and local Worker emulation."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

HERE = Path(__file__).resolve().parent
CONTRACT = json.loads((HERE / "contract.json").read_text())
KIT = HERE.parents[1] / ".workbench/session-kit/node_modules"


def check(rows):
    """Check exact effects and ordering, including the history after an old retry."""
    rev1 = dict(revision=1, request_id="a1", plan="relay")
    rev2 = dict(revision=2, request_id="b2", plan="compare")
    expected = [("saved", 1), ("read", 1), ("repeat", 1), ("stale", 1), ("saved", 2),
                ("repeat", 2), ("conflict", 2), ("read", 0), ("read", 0)]
    for row, (result, count) in zip(rows, expected, strict=True):
        if row != dict(result=result, history=[rev1, rev2][:count]):
            raise ValueError(f"Expected {result} and {count} revisions, got {row}")


def fingerprint():
    return {name: sha256((HERE / name).read_bytes()).hexdigest()
            for name in ("contract.json", "worker.mjs", "miniflare.cjs")}


@contextmanager
def docker_runner():
    """Only remove our uniquely named disposable resources."""
    name = "wb-session-" + uuid4().hex
    subprocess.run(["docker", "build", "-q", "-t", name, str(HERE)], check=True, stdout=sys.stderr)
    try:
        subprocess.run(["docker", "volume", "create", name], check=True, stdout=sys.stderr)
        try:
            def command(empty):
                mount = ["--tmpfs", "/state"] if empty else ["--mount", f"type=volume,src={name},dst=/state"]
                return ["docker", "run", "--rm", "-i", "--network", "none", "--read-only", *mount, name]
            yield command
        finally:
            subprocess.run(["docker", "volume", "rm", name], check=True, stdout=sys.stderr)
    finally:
        subprocess.run(["docker", "image", "rm", name], check=True, stdout=sys.stderr)


def exercise(command):
    rows = []
    # Discard A's response from the clients' perspective. Keep it only for the test oracle.
    for empty, requests in ((False, CONTRACT["before"]), (False, CONTRACT["after"]),
                            (True, [{"room": "orders"}])):
        output = subprocess.check_output(command(empty), text=True, input=json.dumps(requests), timeout=30)
        rows.extend(json.loads(output))
    check(rows)
    return rows


def run(engine):
    report = {"engine": engine}
    if engine == "docker":
        with docker_runner() as command:
            report["rows"] = exercise(command)
        return report
    with TemporaryDirectory() as tmp:
        def command(empty):
            state = Path(tmp) / ("empty" if empty else "retained")
            if engine == "sqlite":
                return [sys.executable, "-B", str(HERE / "store.py"), str(state)]
            return ["node", str(HERE / "miniflare.cjs"), str(state)]
        if engine == "miniflare":
            report["sources"] = fingerprint()
            report["versions"] = {name: json.loads((KIT / name / "package.json").read_text())["version"]
                                  for name in ("miniflare", "workerd")}
            report["versions"]["node"] = subprocess.check_output(["node", "--version"], text=True).strip()
        elif engine != "sqlite":
            raise ValueError("Unexpected engine")
        report["rows"] = exercise(command)
    return report


def recording():
    report = json.loads((HERE / "miniflare-run.json").read_text())
    if report["engine"] != "miniflare" or report["sources"] != fingerprint():
        raise ValueError("The Worker or contract changed. Recheck the local Miniflare evidence.")
    check(report["rows"])
    return report


def estimate(options, sessions=20, rate=50, *, shared=True, external=True):
    """One year in whole euros. All effort and fees are hypothetical inputs."""
    for value, limit in ((sessions, 500), (rate, 300)):
        if type(value) is not int or not 0 <= value <= limit:
            raise ValueError(f"Use a whole number between 0 and {limit}")
    totals = {}
    for key, item in options.items():
        minutes = 60 * (item["setup_hours"] + 12 * item["monthly_hours"])
        minutes += 12 * sessions * item["minutes_per_session"]
        eligible = not ((key == "local" and shared) or (key == "managed" and not external))
        totals[key] = dict(minutes=minutes, euros=(minutes * rate + 30) // 60 + 12 * item["monthly_fee"],
                           eligible=eligible)
    lowest = min(row["euros"] for row in totals.values() if row["eligible"])
    shortlist = [key for key, row in totals.items() if row["eligible"] and row["euros"] == lowest]
    return dict(sessions=sessions, rate=rate, shared=shared, external=external, totals=totals,
                lowest_eligible=shortlist)


def simulate(root, make_draft, **inputs):
    # Recover the same Markdown exports as the Workbench builder in two separate folders.
    exports = {}
    for author, plan in (("A", "relay"), ("B", "compare")):
        folder = root / author
        folder.mkdir()
        target = folder / "orders-decision.md"
        target.write_text(make_draft(CONTRACT["plans"][plan]), encoding="utf-8")
        exports[author] = target
    recovered = {author: path.read_text(encoding="utf-8") for author, path in exports.items()}
    if len(set(recovered.values())) != 2:
        raise ValueError("Expected two different order designs")
    ids = sorted({key for plan in CONTRACT["plans"].values() for key in plan})
    local = {author: [key for key in ids if f"({key})" in draft]
             for author, draft in recovered.items()}
    options = json.loads((HERE / "options.json").read_text())
    measured = run("sqlite")
    recorded = recording()
    return dict(synthetic=True, local=local, sqlite=measured, miniflare=recorded, options=options,
                estimate=estimate(options, **inputs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=("sqlite", "docker", "miniflare"))
    args = parser.parse_args()
    if args.engine == "docker" and not shutil.which("docker"):
        parser.error("The volume check requires Docker CLI and a running local Docker engine.")
    if args.engine == "miniflare" and (not shutil.which("node") or not (KIT / "miniflare").is_dir()):
        parser.error("Install the local Miniflare kit described in labs/shared-sessions/README.md.")
    print(json.dumps(run(args.engine), indent=2))
