# The order exists. Why is the customer still waiting?

A synthetic commerce system creates an order and sends a confirmation. A
network or process interruption occurs after the order transaction commits.
The customer retries. The order exists once, but no confirmation exists.

The business invariant is not merely "return success": each committed order
must eventually have one recorded confirmation or a visible exception.

## Run the experiment

From the repository root:

```sh
python labs/order-confirmation/lab.py
python -m unittest discover -s labs/order-confirmation -v
```

| Metric | Direct notification | Outbox + idempotent consumer |
|---|---:|---:|
| Committed orders | 1 | 1 |
| Confirmations before recovery | 0 | 0 |
| Confirmations after recovery | 0 | 1 |
| Relay delivery attempts | 0 | 2 |
| Additional order on client retry | No | No |

The direct path deliberately has no durable notification intent after the
interruption. Both designs use a stable client order ID to isolate notification
reliability from order deduplication. In the outbox design, a second fault loses
the relay acknowledgement after confirmation commits. Redelivery must not create
a second confirmation.

## What this proves — and what it does not

The transaction can durably commit both the order and its intent to notify.
The consumer records one business effect despite replay. Tests also cover
transaction rollback, conflicting payloads and reopening the consumer database.

This establishes behavior for a sequential SQLite simulation with planned
faults, not measured throughput, actual message broker guarantees, distributed
concurrency, email delivery, SAP behavior or production availability.

Real implementations must handle concurrency and races, retry budgets,
poison messages, monitoring, delayed processing, security, retention,
business reconciliation and alerting. External side effects such as email or
payment need their own idempotency or reconciliation mechanism.

## Your 15-minute exercise

1. Predict the output before running the program.
2. Remove the consumer's duplicate check. What happens on replay?
3. Explain why an outbox alone cannot promise exactly-once email delivery.
4. Describe how you would model the completion SLA, exception owner and
   reconciliation process for SAP S/4HANA order creation. Do not assume that
   SAP exposes an atomic outbox in any given release.

Related: [outbox](../../patterns/transactional-outbox.md),
[idempotency](../../patterns/idempotent-consumer.md),
[architecture model](../../reference-architectures/order-confirmation.md).
