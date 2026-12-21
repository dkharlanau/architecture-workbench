"""Restart a watch at simulated minute four. All state apart from the databases is discarded."""
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from lab import ConfirmationStore, OrderStore, relay
from overdue import DurableWatch, PendingWatch

THRESHOLD = 5
RESTART = 4
LOST_REPLY = 6
# First scan and successful acknowledgement, in simulated minutes from order commit.
SCHEDULES = {"restart": (0, 7), "long": (0, 12), "late": (3, 12), "offline": (6, 12)}
CLOCKS = ("memory", "seen", "commit")


def phase(folder, clock, first, recovery, *, before):
    if before:
        folder.mkdir()
    with closing(OrderStore(folder / "orders.db")) as orders, \
            closing(ConfirmationStore(folder / "confirmations.db")) as confirmations:
        if before:
            orders.create("healthy", 1, committed_minute=0)
            relay(orders, confirmations)
            orders.create("waiting", 1, committed_minute=0)
        watch = PendingWatch(THRESHOLD) if clock == "memory" else DurableWatch(orders, clock, THRESHOLD)
        timeline, changes, repeats = [], [], []
        minutes = range(RESTART) if before else range(RESTART, recovery + 1)
        for minute in minutes:
            if minute == LOST_REPLY:
                relay(orders, confirmations, lose_ack=True)
            if minute == recovery:
                relay(orders, confirmations)
            pending = [key for key, _ in orders.pending()]
            scanned = minute >= first
            if scanned:
                if clock == "memory":
                    changes.extend(watch.observe(minute, pending))
                    repeats.extend(watch.observe(minute, pending))
                else:
                    changes.extend(watch.scan(minute))
                    repeats.extend(watch.scan(minute))
            if clock == "memory":
                active = len(watch.active)
                start = watch.first_seen.get("waiting")
            else:
                history = watch.history()
                active = sum(h["opened"] is not None and h["cleared"] is None for h in history)
                start = history[0]["start"] if history else None
            timeline.append(dict(minute=minute, scanned=scanned, pending=len(pending),
                                 confirmations=confirmations.count(), active=active, start=start))
        return dict(timeline=timeline, changes=changes, repeat_changes=repeats,
                    history=None if clock == "memory" else watch.history())


def before_restart(root):
    return {name: {clock: phase(root / (name + clock), clock, first, recovery, before=True)
                   for clock in CLOCKS} for name, (first, recovery) in SCHEDULES.items()}


def simulate():
    scenarios = {}
    with TemporaryDirectory() as tmp:
        # The child terminates before the replacement monitor starts. Its report is evidence only.
        early = json.loads(subprocess.check_output([sys.executable, "-B", __file__, "--initial", tmp]))
        for name, (first, recovery) in SCHEDULES.items():
            runs = {}
            for clock in CLOCKS:
                run = phase(Path(tmp) / (name + clock), clock, first, recovery, before=False)
                for field in ("timeline", "changes", "repeat_changes"):
                    run[field] = early[name][clock][field] + run[field]
                runs[clock] = run
            scenarios[name] = dict(first_scan=first, recovery=recovery, runs=runs)
    return dict(synthetic=True, restart=RESTART, threshold=THRESHOLD, lost_reply=LOST_REPLY,
                scenarios=scenarios)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--initial":
        print(json.dumps(before_restart(Path(sys.argv[2]))))
    else:
        print(json.dumps(simulate(), indent=2))
