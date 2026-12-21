# Three pickups, two problems

**LAB-002 · Tested locally with synthetic data**

At closing time the warehouse expects three pickup records. P1 arrived twice.
P2 never arrived. P3 says nine boxes, but the approved list says one.
Which record would you write automatically?

```text
Approved batch     Pickup register       Decision
P1  2 boxes   -->  P1  2 boxes           Keep one record
P2  4 boxes   -->  missing               Restore P2
P3  1 box     -->  P3  9 boxes           Keep 9, flag 1 vs 9 for the warehouse lead
```

The register is a local list of tasks. Writing a task never moves a box.
The approved batch is complete and fixed. Each key identifies one pickup.
We can read the list, but cannot change the system that exports it.

## Run and explain

```sh
python3 labs/pickup-recovery/lab.py
python3 -m unittest discover -s labs/pickup-recovery -v
```

Compare `before`, `after` and `restart`. The number of correct records rises
from one to two. All three IDs now exist. One quantity still needs a decision.
Running the check again finds P3 again and keeps one open exception.

A duplicate check alone has no chance to find P2. It never sees a request.
[Reconciliation](../../patterns/reconciliation.md) finds the gap.
[An idempotent write](../../patterns/idempotent-consumer.md) protects a repeated
request. [An exception register](../../patterns/exception-register.md) gives the
dispute an owner. The warehouse lead must check the original evidence before
any physical action. The next part checks that hold in SQLite.

## Try a change

Predict the result if the approved quantity for P3 were nine. In a temporary
copy, change the export and run the program again. Explain why a complete
list matters. What if a late change looks like a missing task?

The simulation covers one closed batch, one process and a SQLite file. It
keeps the first conflict. It does not handle later revisions, extra target
records, physical work, concurrent updates, escalation or identity verification. A manual
check may be cheaper for a small batch. Revisit the design if the list can
change during a run or the business needs an immediate response.

## WB-102 · Three minutes with a warehouse lead

Run `python3 tools/workbench.py demo pickups` for a fresh result. For the
offline replay, run `python3 tools/workbench.py cycle` and open
`.workbench/pickup-demo.html`. The first comparison table covers the batch
before approval. The release history continues from that point.

**First minute.** Ask whether all three IDs are enough to release the batch.
A manual hold depends on someone reading a note. The application checks the
quantity and the saved decision in the same database statement that records
a release. A missing or disputed task cannot pass on its own.

**Second minute.** Try each action. Pause after approval. How many releases
exist now? Here are the observed results if you need to present without a browser.

| Action | Result | Saved releases for P3 |
|---|---|---:|
| Try P3 before approval | Held | 0 |
| Let a picker approve one box | Denied | 0 |
| Let the warehouse lead approve one box | Approved | 0 |
| Release P3 | One box recorded | 1 |
| Reopen SQLite, compare again and retry | Already released | 1 |

**Third minute.** Ask why the register still shows nine. The scan is evidence.
The decision stores the approved quantity separately. A unique pickup ID
prevents a second release. Remove the exception register in the builder and
explain who would see the conflict. Compare [four messaging options](../../projects/messaging-platforms/README.md)
for carrying the request or reporting the result.

The role is a simulated input. This exercise assumes one writer, one closed
batch and one release per pickup. Real identity checks, physical dispatch
and partial releases need separate controls.
