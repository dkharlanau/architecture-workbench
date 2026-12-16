# Transactional outbox

**ID:** PAT-001 · **Maturity:** demonstrated in a sequential lab

## Problem
An application stores a business record and separately publishes a message.
If either action succeeds without the other, dependent processes may miss work.

## Decision
Store both the business record and publish intent in one local transaction.
Relay pending intents asynchronously. A relay can crash after delivery but
before acknowledging the intent; receiving logic must tolerate replay.

## Alternatives
- Direct synchronous call: simple when a timely response is required, but
  it does not make independent commits atomic.
- Periodic reconciliation: can recover missing work when latency is flexible.
- A supported platform-native mechanism: prefer it where its real guarantees
  satisfy the business invariant.

## Constraints
Requires control over the transactional boundary. It adds operational work
(queue lag, retention, backlogs, duplicate delivery, event evolution).
Do not insert into a vendor-managed database directly to implement this
pattern. Investigate supported extension points for the specific product.

## Evidence
[Order lab](../labs/order-confirmation/README.md) exercises independent
SQLite stores, rollback and lost acknowledgement. No production broker or
parallel relay has been tested.

Further reading: [Azure cloud design patterns](https://learn.microsoft.com/azure/architecture/patterns/).
