# Synchronous calls or asynchronous messages?

**ID:** CMP-001 · **Maturity:** decision aid, not benchmarked

Neither option is universally superior.

| Decision dimension | Synchronous request | Asynchronous message |
|---|---|---|
| Immediate answer | Natural fit | Requires status lookup, callback or event |
| Dependency outage | Can block the caller | Can buffer work if infrastructure supports it |
| Completion visibility | Answer can be immediate but ambiguous on timeout | Needs explicit lifecycle and correlation |
| Recovery | Retry or reconcile | Redelivery, replay or reconcile according to platform |
| Ownership | Caller handles response and errors | Producer/consumer and platform owners share duties |

For a checkout, validate the order synchronously where the user needs an
immediate answer, then consider asynchronous confirmation after commitment.
If a business requirement demands immediate confirmation, this split might
not satisfy it. Do not equate every HTTP API with synchronous business
processing, or every broker with guaranteed delivery.

Use [the integration playbook](../decision-playbooks/reliable-integration.md)
to identify decision criteria. Compare actual service guarantees and costs
rather than selecting a tool from the table.
