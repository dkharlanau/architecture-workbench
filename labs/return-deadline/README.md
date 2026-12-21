# Can the right balance still be late?

**LAB-013 · Returns lead · Synthetic SQLite exercise**

Order O7 has two approved returns. R1 is worth 1,200 cents and R2 is
worth 800. Both approvals commit at minute zero. The process stops before
either credit reaches the local ledger.

**Make a prediction.** The returns lead promises a local credit for each
return within five minutes of approval. A relay can start at minute one.
A list comparison can start at minute eight. Each batch takes two minutes.
Which recovery path keeps the promise? What could a closing balance of
2,000 cents hide?

## Try it in five minutes

From the project root, use Python 3.11 or newer.

```sh
python3 tools/workbench.py demo returns
python3 tools/workbench.py demo returns --json
```

For a group exercise, run `python3 tools/workbench.py cycle` and open
`.workbench/returns.html`. Pause at each question before showing the
next step.

1. **Approve both returns.** Ask whether the order ID alone can identify
   a credit. Draw the record that has to survive the stop.
2. **Find the work.** Explain how the relay and the scan learn what to
   send. Ask for the latest safe start time.
3. **Lose the reply.** Restart the receiver and repeat both requests.
   Change R2 to 900 cents. Who can decide whether the amount is correct?
4. **Reveal the results.** Compare the final count with the on-time count.
   Open **Build a solution**. Keep the idempotent consumer, clear the
   transactional outbox and choose reconciliation. Change the deadline
   from **5 min** to **10 min**. Save both decisions.

## What transfers from the other cases?

```mermaid
flowchart LR
  A[Two approved returns on O7] --> B[Save intents with approvals]
  A --> C[Compare approvals with credits]
  B --> D[Relay at minute 1]
  C --> E[Scan at minute 8]
  D --> F[Check return ID and amount]
  E --> F
  F --> G[Keep first credit time]
  F --> H[Hold conflicting amount for returns lead]
```

Read the two branches as separate experiments. The
[Orders case](../order-confirmation/README.md) gives us an
[outbox](../../patterns/transactional-outbox.md). It saves a delivery
intent with each approval. The [Pickups case](../pickup-recovery/README.md)
gives us [reconciliation](../../patterns/reconciliation.md). It compares
a closed list of approvals with the ledger. Both can supply work to an
[idempotent consumer](../../patterns/idempotent-consumer.md), a receiver
that recognises a repeat and keeps one local effect.

The key has to change. Order O7 is common to both returns. Using O7 alone
would make a valid second credit look like a repeat or a conflict. Use
the return ID, then compare the order and amount on every repeat. This
assumes one credit per return. Split payments would need a more precise key.

<details>
<summary>Compare your prediction with the observed run</summary>

| Local observation | Outbox and receiver | Comparison and receiver |
|---|---:|---:|
| Worker starts at minute | 1 | 8 |
| Both credits saved at minute | 3 | 10 |
| Credits present by minute 5 | 2 | 0 |
| Final number of credits | 2 | 2 |
| Total cents after retry | 2,000 | 2,000 |
| New entries on repeat | 0 | 0 |

Both receivers kept R2 at 800 cents and reported a conflict for 900.
The returns lead owns the investigation. The experiment returns a
conflict to the caller. A durable case queue and staff response remain
outside this test.

</details>

## Why the builder rejects one complete chain

Both chains provide repeatable delivery and one local effect. Neither
property says when the effect happens. The [case](../../factory/cases.json)
adds a clock. Approval starts it. The first successful ledger write
stops it for each return. The retry must preserve that time.

```text
latest start = deadline − batch processing time
             = 5 − 2 = minute 3
```

Try each command separately. Exit code 1 means the draft contains a gap.
The second command deliberately produces one.

```sh
python3 tools/workbench.py compose returns PAT-001 PAT-002
python3 tools/workbench.py compose returns PAT-003 PAT-002
python3 tools/workbench.py compose returns PAT-003 PAT-002 --due 10
python3 tools/workbench.py compose returns PAT-001 PAT-002 --due 2
```

At five minutes, the scan starts five minutes too late. At ten minutes
it fits exactly. A one-minute delay would break the promise. At two
minutes neither path fits. Changing the deadline changes how we judge
the same writes. It does not make a worker faster.

Remove the receiver and both paths lose their duplicate protection.
Remove the delivery path and the receiver has nothing to process.
Select both paths together and the builder shows the earliest possible
finish under an independence assumption. We have no combined run.
Competing workers could change the timing.

## Decision record

For the five-minute rule, first check whether an approved platform queue
already records the return ID, survives restart and meets the time limit.
If we control the approval transaction, pilot the outbox and guarded
receiver. The relay needs monitoring. The returns lead owns late or
disputed credits. A direct call alone can disappear after approval.
A manual check at closing time may suit a less urgent process. A scan
can be enough when its schedule leaves time to recover.

Before accepting a real design, measure queue delay and processing time
under load. Repeat the test with a late worker and restart the receiver
after a lost reply. Confirm that a changed amount reaches an owner.
Revisit the decision if approvals can change, more than one payment is
allowed or the promise concerns settlement at the bank.

## Evidence and limits

The [runner](lab.py) writes two temporary SQLite files per path and
reopens them. The [tests](test_returns.py) check saved amounts, conflicts,
a partial ledger, the inclusive cutoff and a schedule where the scan wins.
The [builder tests](../../tests/test_workshop.py) remove the time check
and show why the same late design passes a check of block inputs alone.

```sh
python3 -m unittest discover -s labs/return-deadline -v
python3 -m unittest discover -s tests -p test_workshop.py -k return -v
```

The minutes are synthetic inputs. Both entries in a batch use the same
simulated finish time. The stop is a close and reopen of the database.
The sender retains the batch for a retry after the reply is lost.
No external payment, wall-clock performance, concurrent delivery,
host failure or staffed escalation was tested.

In the [MCP timeout exercise](../ai-observability/README.md#did-the-timed-out-tool-already-save-the-credit),
the same receiver handles a single credit after a real client timeout.
Predict whether the retry can move the original credit time.

**Teach it back.** A colleague sees two correct credits and closes the
incident. Use [$workbench-compose](../../skills/workbench-compose/SKILL.md)
to show what the deadline changes. Ask which two timestamps support
the decision and why the order ID cannot identify the work.
