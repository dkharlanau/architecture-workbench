# Which pickup needs a backfill?

**LAB-010 · Data owner · Synthetic SQLite exercise**

The warehouse closes a batch with three approved pickups. Its task register
shows only P1. Yesterday the producer changed how it describes a box. Today
the old reader cannot understand some records.

| Pickup | Approved boxes | What the old reader sees |
|---|---:|---|
| P1 | 2 | The same approval twice |
| P2 | 4 | No readable approval |
| P3 | 1 | A version it cannot read |
| P4 | Outside this batch | A later record |

**Predict the repair.** Which pickup would you restore from the closed
list? Which should wait for a reader upgrade? Would a draft for P2 change
your answer?

## Try both feeds in three minutes

From the repository root run `python3 tools/workbench.py cycle` and open
`.workbench/replay.html`. Or run a fresh experiment in the terminal.

```sh
python3 tools/workbench.py demo replay
python3 tools/workbench.py demo replay --json
```

1. **Read the business events.** Open the source records. Compare the
   delivered positions with the approved list. Predict the action for
   P2, P3 and P4, then check your plan.
2. **Switch to row changes.** Find the P2 insert. Check its state and
   look for the update. Explain why two row changes can represent a single
   approval. Compare the final position on each feed.
3. **Restart.** Compare the mixed reader with the reopened register.
   Count new tasks on the last pass. Would counting messages give you
   the same answer?

## Follow the same approval down two paths

A **business event** records a fact the producer chose to publish. Here
it is `PickupApproved`. **Change data capture** (CDC) records database
changes. In this exercise a SQLite trigger records the row after each
insert or update. The reader must understand how the application approves
a pickup.

```text
Source transaction               Business events        Captured row changes
Insert P1 as draft                                      1  P1 draft
Approve P1                       1  P1 approved         2  P1 approved
Insert P2 as draft                                      3  P2 draft
Approve P2                       2  delivery lost       4  delivery lost
Change the source layout
Insert P3 as draft                                      5  P3 draft
Approve P3                       3  P3 approved         6  P3 approved
────────────────────── freeze approved IDs, quantities and both positions ───
Insert and approve P4            4  next batch          7–8  next batch
```

The source records all approvals. The delivery simulation drops the P2
approval from each feed and repeats the P1 approval. A position identifies
a record within one feed. The two position numbers cannot be compared
across feeds. Both readers use the stable pickup ID to identify the task.

| Source | Older representation | Newer representation | Who owns the change? |
|---|---|---|---|
| Business event | v1 has `{"boxes": 2}` | v2 has `{"quantity": {"value": 1, "unit": "box"}}` | The pickup service owner publishes both meanings. The consumer owner maintains the reader. |
| CDC | Layout 1 uses `qty` | Layout 2 uses `box_count` | The database owner coordinates the rename with the capture and consumer owners. |

The old reader accepts only version 1. The mixed reader checks both
formats, requires a positive whole number of boxes and rejects an
unrecognised unit. The two changes happen together in this example.
They can evolve independently in a real project.

<details>
<summary>Compare your repair with the recorded experiment</summary>

Both feeds produced the same register in separate databases.

| Pass | Saved before repair | Held | Restored from the list | Saved after repair |
|---|---|---|---|---|
| Old reader, inspect only | P1 | P3 | None | P1 |
| Both versions | P1, P3 | None | P2 | P1, P2, P3 |
| Reopen and repeat | P1, P2, P3 | None | None | P1, P2, P3 |

A **replay** reads the delivered inputs again. The upgraded reader can
recover P3 from those inputs. A **backfill** fills a gap from a trusted
copy. P2 needs the four boxes on the approved list because its approval
never reached either reader. Its draft alone gives no authority to act.
The final register has three tasks for seven boxes. No boxes moved.

</details>

## Decision record · Freeze the comparison before repairing it

**Proposed for this closed batch.** The data owner certifies one snapshot
of the approved IDs and quantities together with the inclusive cutoffs.
This run covers event positions 1–3 or CDC positions 1–6. Only a missing
approved ID inside this snapshot may be restored. P4 remains outside even
though the current database now contains it.

Use business events when the team can publish approvals explicitly. They
spare consumers from interpreting every draft, but producers must maintain
versioned meanings. Use CDC when the source can expose row changes and the
consumer can prove which transitions count. The adapter then depends on the
source layout. If a daily check is fast enough, comparing a certified
export with the register may be simpler than running either feed.

**Stop conditions.** Hold unreadable records for the contract owner. Send
quantity disputes and extra target IDs to the warehouse lead. If the
snapshot is incomplete or the cutoff is unclear, suspend the repair. A
later copy of the live table could include tomorrow's work. Keep old
decoders until the data owner has accounted for retained history, offline
copies and the longest permitted replay window.

**Acceptance check.** Reopen the register and replay the same batch. The
three approved IDs and quantities must match, P1 must appear once, P4
must be absent and the second repair must create nothing. Review the
design if approvals can be corrected or cancelled. A stable pickup ID
alone cannot order multiple revisions.

## Check the implementation

```sh
python3 -m unittest discover -s labs/event-replay -v
```

The [runner](lab.py) writes the event body with the approval, renames a
real SQLite column, and captures the changed row layout with
[SQLite triggers](https://www.sqlite.org/lang_createtrigger.html).
It reuses the [pickup register](../pickup-recovery/lab.py) for duplicate
handling and [reconciliation](../../patterns/reconciliation.md). The
[tests](test_replay.py) also cover a rolled-back write, a wrong unit,
an unsupported version, a conflicting target and reversed input order.

This example assumes one writer, one immutable approval per pickup, a
known feed envelope and a full replay from the start. Reader holds are
recomputed from retained inputs. The example has no durable quarantine,
delete handling or distributed checkpoint protocol. It tests local triggers.
For a comparison with log-based CDC, see the [Debezium PostgreSQL connector
guide](https://debezium.io/documentation/reference/stable/connectors/postgresql.html).
No connector, broker or production database ran here.

## Teach it back

A support team replays ticket events. A ticket was closed yesterday
and reopened this morning. Can today's open-ticket list repair yesterday's
closure report? Give the owner two sentences before checking the answer.

<details>
<summary>One defensible answer</summary>

Today's list includes changes beyond yesterday's cutoff. Ask the data
owner for a snapshot at closing time or an ordered history with revisions
before reconstructing the report.

</details>

Ask [$event-replay-review](../../skills/event-replay-review/SKILL.md) to
challenge your proposed repair list. Compare with [API compatibility](../order-contracts/README.md)
when old clients can still send older records after a rollout.
