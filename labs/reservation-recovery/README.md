# Can we close a cancelled order?

**LAB-008 · Fulfilment lead · Synthetic SQLite exercise**

A warehouse has ten units. Order R-17 pays €120 and reserves two. Order
R-18 takes one more. The carrier refuses R-17 before dispatch. A warehouse
operator offers to restore the opening balance of ten. Would you agree?

Before reading the results, predict the free stock, the refund still owed
and the person responsible if the payment service refuses the refund.

## Run a three-minute workshop

Use Python 3.10 or later with SQLite. From the repository root, run
`python3 tools/workbench.py cycle` and open `.workbench/reservations.html`.
The questions reveal a recorded run. For fresh results in the terminal use

```sh
python3 tools/workbench.py demo reservations
python3 tools/workbench.py demo reservations --json
```

1. **Follow the warehouse.** Start with Manual recovery. Check the other
   order before choosing a balance. Read the release count after a late
   copy of the request arrives.
2. **Follow the money.** The first refund was rejected before the write.
   On the next attempt the reply disappears. Stop here. What can the
   caller prove? Make a prediction, then compare the ledger with the case.
3. **Change who acts first.** Choose Compare the saga. Watch the Actor
   column. After the last step, compare both methods before anyone intervenes.
   Would a staffed checklist meet your warehouse deadline?

## Draw the three records

A **compensation** is a new action that offsets a previous business effect.
A release returns reserved stock. A refund offsets a charge. Each system
keeps the original record. A **saga** coordinates a sequence of local writes
and the recovery actions needed if a later step fails.

```text
Before cancellation                    Recovery after carrier refusal

Stock saves R-17 and R-18    ◄── release R-17 ──┐
                                                 │
                                     Case saves the next step
                                                 │
Payments saves charge R-17   ◄── refund R-17 ────┘
                             ── confirmation ──► close case
```

Each box has its own SQLite file. A participant closes its transaction
before the case advances. Losing the reply between those two writes is
enough to leave the records out of step.

<details>
<summary>Check the observed balances and the two recovery paths</summary>

| Observation | Free stock | Refund owed in ledger | Open case owner |
|---|---:|---:|---|
| Carrier refuses R-17 | 7 | €120 | Fulfilment lead |
| Release saved | 9 | €120 | Payments team |
| Refund rejected before write | 9 | €120 | Payments team |
| Duplicate release arrives | 9 | €120 | Payments team |
| Refund saved, reply lost | 9 | €0 | Payments team |
| Same refund key confirmed | 9 | €0 | Case closed |

At the lost reply, the ledger is visible to the test observer. The caller
still has an unknown outcome. The payment service finds the earlier refund
when the same full reversal returns. The final counts are one release and
one refund. The other order keeps its unit throughout.

The manual checklist waits for a person with seven free units. The
coordinator reads the saved step, releases stock and stops on the refund
rejection with nine free units. Both still owe €120 at their first handoff.
The lab measures no human response time.

</details>

## Review the failure with an engineer

The [simulation](lab.py) starts with a captured payment and two saved holds.
The carrier refusal is a fixture. There is one immutable charge and one
reservation per order. Each ledger uses the order ID as the unique key for
one full reversal. The receiver derives the value from its original record
and checks the saved amount on a repeat. A partial refund needs a different
operation key and a limit across all refunds.

| Trigger | What to check | Next action and owner |
|---|---|---|
| Manual refund requested before release | Saved case step | Fulfilment lead checks the required sequence. This example rejects the early action. |
| Lost stock reply | R-17 release record and R-18 hold | Fulfilment lead resumes with the same release key. |
| Refund rejected before write | Outstanding amount and rejection reason | Payments team fixes the cause before resuming. A lasting refusal keeps the case open. |
| Refund reply missing | Refund record for the original charge | Payments team checks the result or repeats under the tested key contract. |
| Unknown original or conflicting value | Both ledger entries | Stop and investigate. A conflict cannot confirm a step. |

Run `python3 -m unittest discover -s labs/reservation-recovery -v`.
The [restart test](test_recovery.py) starts another Python process after
the payment write and before confirmation. It must find the saved refund,
close the case and make no second payment. The test also checks a mismatch
by inserting a €1 reversal against a €120 charge in an isolated database.

## Decision record · Who should drive recovery?

**Proposed for this example.** The fulfilment lead owns the cancellation
until a stock release is confirmed. The payments team then owns the refund.
Close only after both effects are confirmed. Track open cases by age, owner,
amount due and units held. Agree on a review deadline with both teams.

Choose a shared checklist when case volume is low and the team can review
each case on time. Check an existing order system's cancellation workflow
first. Choose a coordinator if waiting for manual review would hold scarce
stock too long. It needs durable progress, safe repeat commands and an
operator for unresolved cases. Leaving the order alone keeps the two units
reserved and the charge outstanding.

Revisit this decision if dispatch may already have happened, a refund is
partial, or the payment provider cannot recognise the same request again.
The test covers a single worker and local records. It cannot prove bank
settlement, physical stock movement or safe retries against a real provider.

## Try another case

An agent cancels a hotel stay and a train ticket. The hotel confirms. The
train tool times out. Give the traveller a two-sentence update. Name the
missing fact, who checks it and when you can close the case.

<details>
<summary>Compare your explanation</summary>

The hotel confirmed cancellation, and we are still checking whether the
train ticket was cancelled and refunded. The travel desk will check the
original booking with the carrier before repeating the request and will
close the case once both outcomes are confirmed.

</details>

Ask [$distributed-process-review](../../skills/distributed-process-review/SKILL.md)
to challenge your answer. Follow the [integration playbook](../../decision-playbooks/reliable-integration.md),
[duplicate handling](../../patterns/idempotent-consumer.md) and
[exception ownership](../../patterns/exception-register.md). Compare the
[compensating transaction](https://learn.microsoft.com/en-us/azure/architecture/patterns/compensating-transaction)
and [saga](https://learn.microsoft.com/en-us/azure/architecture/patterns/saga)
patterns with the local assumptions above.
