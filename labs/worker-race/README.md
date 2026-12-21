# Two workers, one packing request

**LAB-003 · Tested locally · Integration engineer**

The warehouse gets request R-17 twice. Both workers open the register. Both
see an empty page. If each adds a task, how many boxes might the team pack?

**Business rule.** One request ID may create one local task. If the quantities
differ, the order owner must investigate. The first writer can win with the
wrong quantity.

## Three-minute demo

Run from the project root.

```sh
python3 tools/workbench.py demo race
python3 tools/workbench.py demo race --json
python3 -m unittest discover -s labs/worker-race -v
```

For an offline replay, run `python3 tools/workbench.py cycle` and open
`.workbench/race-demo.html`. The saved run is also in `.workbench/race.json`.

**Minute one.** Choose **Read first** and start both workers. Pause before
revealing the writes. Each worker has read zero rows. What stops both of
them saving a task?

```text
Worker A   read 0  ──┐                ┌── insert R-17
                     ├── both ready ──┤
Worker B   read 0  ──┘                └── insert R-17
```

Two threads use separate connections to a fresh SQLite file. A barrier
holds the first worker until the second arrives. Each statement commits
separately. Both workers can pass the check even though SQLite processes
the writes in sequence. Neither read reserves the ID.

**Minute two.** Compare the three rules with two boxes on both requests.
Then select **Different quantities**. The observed results on SQLite 3.54.1
were as follows. Either worker can win.

| Write rule | Two and two | Two and five | Saved tasks |
|---|---|---|---|
| Read first, no unique key | Both save | Both save | 2 |
| Read first, unique key | One key error | One key error | 1 |
| Guarded insert, unique key | One repeat | One conflict | 1 |

**Minute three.** Open the lock test. A separate connection holds the write
lock. The test worker reports busy with a 50 ms wait limit. It saves zero
rows. The ordinary races allow 2,000 ms for locks. There are no application
retries. The barrier has a separate ten-second safety limit.

**Question for the room.** Can we treat every failed insert as a repeat?
No. A matching request can reuse the result. A different quantity needs
review. A busy database leaves the operation pending.

## Decision

Use [an idempotent consumer](../../patterns/idempotent-consumer.md) with a
unique request ID. The guarded version skips the early read. It uses
`INSERT ... ON CONFLICT(request) DO NOTHING` and reads the saved quantity
only when the insert was skipped. The row itself is the local effect.
In the builder, remove the consumer from Orders to see which goal is lost.

A single writer may be enough if all work already passes through one process.
Keep a unique key for restarts. A normal insert with explicit handling of
the unique error can also work. Compare values before calling it a repeat.

The example assumes fixed, complete requests and immutable rows. It reports
a conflict without resolving it. Revisit the design for edits, partial
shipments or a remote service. The test covers no physical packing, network,
broker, other database or production retry policy.
