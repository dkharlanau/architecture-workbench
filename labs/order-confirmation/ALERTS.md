# Does the alert survive a restart?

**LAB-001 · Order operations · WB-114**

An order commits at 09:00. The monitor first sees the pending confirmation
at 09:03 and restarts at 09:04. The team promises to investigate after
five minutes without a recorded reply.

**Make a prediction.** Does the incident open at 09:05, 09:08 or 09:09?
Each answer describes a different clock. Which one would you put on an
operator's screen?

## Try it in five minutes

From the repository root, use Python 3.11 or newer. No other packages
are needed for this experiment.

```sh
python3 tools/workbench.py demo alerts
python3 tools/workbench.py demo alerts --json
python3 -m unittest discover -s labs/order-confirmation -v
```

For the interactive version, run `python3 tools/workbench.py cycle` and
open `.workbench/alerts.html`. The page replays the results from the build.
The terminal commands run a fresh experiment in temporary databases.

1. **Quick recovery.** Predict the first alert for each clock. The relay
   records the reply at minute seven. Can a watch miss the entire incident?
2. **Long delay.** Keep the same first scan. Move the reply to minute
   twelve. Measure how much time the restart cost.
3. **First scan at 3.** Keep the reply at twelve. Which two clocks used
   to agree? Move the slider to minute six and compare the receiver's
   confirmation count with the sender's pending count.
4. **First scan at 6.** The deadline passes before the first scan. Find
   the earliest time an operator could have seen an open alert.

## Follow one pending order

```mermaid
flowchart LR
    A[Save order] --> B[(Order, start time and outbox)]
    B --> C[Relay]
    C --> D[(Recorded confirmation)]
    D -. Reply may be lost .-> C
    C -->|Record reply| B
    B -->|Scan pending intents| E[Watch]
    E --> F[(Incident history)]
    F --> G[Order operations]
```

One healthy order finishes before the first scan. A second order waits.
At minute six, the relay sends the second request. The receiver saves the
confirmation, but the reply is lost. The sender still has one pending
intent. The two counts describe different facts.

**What the operator sees.** Use the order clock for a promise measured
from acceptance. Display the order time, first observation, deadline,
opening and clearing times separately. The deadline is the start plus
five minutes. The alert opens on the first scan at or after the deadline
that still sees a pending intent. The alert clears on the first scan that
sees the recorded acknowledgement. This gives the operator a way to
distinguish a slow relay from a late monitor.

<details>
<summary>Compare your prediction with the local runs</summary>

Each cell under a clock is the minute when its alert opened. Each clock
ran against its own copy of the orders. A real team would select one rule
for this incident.

| Schedule | First scan | Reply recorded | Memory | Saved scan | Commit |
|---|---:|---:|---:|---:|---:|
| Quick recovery | 0 | 7 | No alert | 5 | 5 |
| Long delay | 0 | 12 | 9 | 5 | 5 |
| First scan at 3 | 3 | 12 | 9 | 8 | 5 |
| First scan at 6 | 6 | 12 | 11 | 11 | 6 |

In the opening example, **09:05** is the order deadline. The saved
observation gives 09:08 because its clock started three minutes later.
The new process first saw the order at 09:04 and would reach five minutes
at 09:09 using memory alone.

With a first scan at 09:06, the order was already due at 09:05. The
incident record shows both times. Backdating the opening would hide a
minute of monitoring delay.

Every repeated scan produced zero extra changes. All open alerts cleared
when the relay recorded the reply. Every run ended with two orders, two
recorded confirmations and no pending intent.

</details>

## What to do at minute six

1. Look up the pending order ID in the receiver's accepted records.
   If the confirmation exists, check whether the relay can safely repeat
   the same request and receive an acknowledgement.
2. If the receiver is unavailable, keep the outcome open. Hand it to
   Order operations with the ID, deadline and last reliable observation.
   A missing reply alone gives no authority to send another email.
3. Confirm that the pending intent is acknowledged and the incident has
   a clearing time. Check the receiver still has one effect for this ID.
   Customer delivery needs separate evidence.

The exercise records a local alert transition. No person receives a page.
If notification matters, track its own delivery attempts and acknowledgements.
A process can fail after saving the alert and before notifying anyone.

## Decision record · Which clock should we keep?

**Decision for this exercise.** Order operations owns a five-minute
deadline measured from the saved order. The order service supplies the
start in the same transaction as the order and delivery intent. The
watch keeps one incident history per order. Five minutes is an example
chosen for the lesson.

| Option | What it measures | Where it fits |
|---|---|---|
| Manual check | What someone sees when they look | A small queue with an agreed review time and backup owner |
| Memory | Continuous observation by the current process | Short experiments where a reset is acceptable |
| Saved first scan | Time since the first recorded observation | A promise that starts when the monitor detects work |
| Saved order time | Time since acceptance, including time before detection | An order deadline with a trustworthy source timestamp |

Use a standard monitor when it can express the same rule. A waiting
period on an alert expression starts from its observed condition. If the
expression already checks that the order is five minutes old, another
five-minute wait can delay the alert further. Compare with the
[Prometheus alerting rule guide](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).
The lab does not run Prometheus.

**Revisit the choice** if clocks come from different systems, the same
order can require a second confirmation, or acknowledged outbox rows
can disappear before the monitor reads them. A second episode needs
a distinct occurrence key. A monitor that never scans cannot report
its own missed deadline. Give a separate observer responsibility for
checking the last successful scan.

## Inspect the implementation

- [Order store](lab.py) saves the supplied simulated commit minute in
  the order transaction. Repeating the same order leaves its time intact.
  Existing orders without a trusted time keep that gap.
- [Watch](overdue.py) retains the original memory example. The durable
  version takes a [SQLite write transaction](https://www.sqlite.org/lang_transaction.html)
  before reading pending work. An [insert on conflict](https://sqlite.org/lang_upsert.html)
  preserves the first observation. A conditional update opens the
  incident only if the opening time is empty. A recorded reply permits
  one clearing update.
- [Restart runner](alerts.py) ends the first Python process before
  minute four. The replacement opens the same SQLite files. The first
  process's report is used only to assemble the teaching timeline.
- [Tests](test_alerts.py) check rollback, retries, independent orders,
  a repeated scan after reopening, two competing connections and invalid
  time inputs. A missing commit time stops and rolls back the whole
  commit-clock scan. Treat that failure as a monitoring gap. Investigate
  the source before relying on the watch again.

The simulation uses one shared minute scale and one intent per order.
If an open incident's outbox row disappears, the watch leaves it open.
If work was already acknowledged before the first scan, the watch cannot
tell whether it was late. Historical deadline reporting also needs a
reliable completion time. This exercise tests a process restart
with saved SQLite files. Power loss, distributed failover, lock recovery,
external notification and human response times remain unverified.

## Teach it back with an agent call

Run `python3 tools/workbench.py obs hook-demo` from the
[AI observability lab](../ai-observability/README.md). Session B has a
tool start with no matched result. Would a five-minute gap prove that
the service failed? What time and identifier would you need before
repeating a tool that changes a record?

<details>
<summary>One defensible answer</summary>

The hook marks an observation. The service may have saved its effect
even if the result hook is missing. Ask for the service's acceptance time
and a stable operation ID, then look up the effect. Keep the outcome
unknown if the receiving system cannot confirm it.

</details>

Use [$alert-review](../../skills/alert-review/SKILL.md) to review another
deadline, or return to the [order and relay exercise](README.md).
