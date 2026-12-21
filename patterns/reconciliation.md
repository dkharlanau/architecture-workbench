# Reconciliation

**PAT-003 · Demonstrated in [LAB-002](../labs/pickup-recovery/README.md)**

A warehouse has a complete list of approved pickups. The task register has a
gap. A worker can retry a failed request, but who retries a request that never
arrived?

Compare the two lists for the same closed period, using a stable pickup ID.
For each missing item, submit the original ID and quantity again. Check both
the ID and the value. If quantities differ, send the case to the
[exception register](exception-register.md). Protect repeated submissions with
[an idempotent consumer](idempotent-consumer.md).

A scheduled scan costs time and can delay recovery. A late export can make a
valid change look like an error. Agree on who closes the batch and how to
handle corrections. Avoid automatic repair if the effect cannot be repeated
safely. A small team may prefer a daily manual comparison. When you own the
original write, consider an [outbox](transactional-outbox.md) for faster delivery.

In [the returns case](../labs/return-deadline/README.md), the scan finds
both missing credits. It finishes at minute ten. A five-minute deadline
requires an earlier start even though both lists agree at the end.

In [the replay exercise](../labs/event-replay/README.md), a changed event
can look like a missing task. Check received records and reader failures
before copying a value. Define which source positions belong to the batch.

**Check.** Remove P2 and change the quantity on P3. Two passes must restore
one P2, keep the disputed quantity and report the difference. The lab checks
one direction only. It cannot find extra work outside the approved list.
