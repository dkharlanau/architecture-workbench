# Idempotent consumer

**ID:** PAT-002 · **Maturity:** demonstrated in sequential and concurrent SQLite labs

## When it helps
A receiver may see a message more than once after a lost acknowledgement or
retry. The business operation must not run twice.

## Decision
Use a stable event identity, enforce uniqueness durably and record successful
processing atomically with the local business effect. Reject a conflicting
payload for the same identity rather than treating it as a legitimate replay.

## Trade-off
Durable identity records consume storage and require a retention policy.
A natural business key may work if it actually identifies one operation;
one customer ID is not sufficient for all of that customer's orders.

In [the returns case](../labs/return-deadline/README.md), two valid credits
share an order ID. Check the return ID and keep the first saved minute
on a repeat. Otherwise a later retry can make an on-time credit look late.

## Where it is not enough
A local database cannot atomically protect a payment at a remote provider.
Use a provider idempotency guarantee where available or reconcile explicitly.
Consider concurrent callers and compare-and-set behavior in the actual database.

## Evidence
[Order lab](../labs/order-confirmation/README.md) demonstrates a lost ack,
duplicate relay delivery and restart. It uses one writer.
[Two workers](../labs/worker-race/README.md) compares two writers with and
without a unique key. A guarded insert distinguishes a repeat from a conflict
by comparing the stored value after a skipped insert.
[Enterprise Integration Patterns](https://www.enterpriseintegrationpatterns.com/) provides the broader messaging pattern vocabulary.
