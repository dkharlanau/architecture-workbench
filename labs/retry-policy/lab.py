"""A virtual clock and a shared packing service. All data is synthetic."""
import json

POLICIES = {
    "once": "One attempt",
    "immediate": "Immediate",
    "budget": "Retry budget",
    "breaker": "Circuit breaker",
}
ORDERS = {"D": 0, "A": 2, "B": 1, "C": 4}


def run(policy, outage, deadline):
    # The validation gate is available throughout the packing outage.
    due = dict.fromkeys(ORDERS, 0)
    attempts = dict.fromkeys(ORDERS, 0)
    saved, rejected, events = {}, [], []
    failures = 0
    probe_at = None
    for second in range(deadline + 1):
        for order in list(due):
            if second < due[order] or (probe_at is not None and second < probe_at):
                continue
            probe = probe_at is not None
            attempts[order] += 1
            if ORDERS[order] <= 0:
                result = "invalid"
                rejected.append(order)
                del due[order]
            elif second >= outage:
                result = "saved"
                saved[order] = second
                del due[order]
                failures, probe_at = 0, None
            else:
                result = "unavailable"
                failures += 1
                if policy == "once" or (policy == "budget" and attempts[order] == 3):
                    del due[order]
                elif policy == "budget":
                    due[order] = second + 2 ** (attempts[order] - 1)
                elif policy == "breaker" and failures >= 2:
                    probe_at = second + 3
                # Immediate retries start on the next tick, with no added wait.
            events.append(dict(second=second, order=order, result=result, probe=probe))

    return {
        "requests": len(events),
        "first_save_s": min(saved.values(), default=None),
        "all_saved_s": max(saved.values(), default=None) if len(saved) == len(ORDERS) - len(rejected) else None,
        "completed": list(saved),
        "rejected": rejected,
        "pending": sorted(ORDERS.keys() - saved.keys() - set(rejected)),
        "events": events,
    }


def simulate(outage=5, deadline=8):
    if any(type(n) is not int or not 0 <= n <= 60 for n in (outage, deadline)):
        raise ValueError("Choose whole seconds from 0 to 60")
    runs = {key: run(key, outage, deadline) for key in POLICIES}
    cap = 10
    return {
        "synthetic": True, "outage_s": outage, "deadline_s": deadline,
        "request_target": cap, "labels": POLICIES, "orders": ORDERS, "runs": runs,
        "qualifying": [key for key, row in runs.items()
                       if row["all_saved_s"] is not None and row["requests"] <= cap],
    }


def summary(report):
    yield (f"LAB-007 · Synthetic packing queue · ready at {report['outage_s']} s · "
           f"deadline {report['deadline_s']} s · target ≤ {report['request_target']} calls")
    yield "Policy             Calls   First save   All saved   Saved IDs   Pending   Invalid"
    for key, row in report["runs"].items():
        def when(field):
            return "—" if row[field] is None else f"{row[field]} s"

        yield (f"{POLICIES[key]:18} {row['requests']:5}   {when('first_save_s'):>10}   "
               f"{when('all_saved_s'):>9}   {','.join(row['completed']) or '—':11} "
               f"{','.join(row['pending']) or '—':9} {','.join(row['rejected'])}")
    yield "Meets both targets · " + (", ".join(POLICIES[k] for k in report["qualifying"]) or "none")
    yield "— means unobserved or empty. Send D for correction. Give pending IDs to the service operator."


if __name__ == "__main__":
    print(json.dumps(simulate(), indent=2))
