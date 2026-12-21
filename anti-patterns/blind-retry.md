# Blind retry

**ID:** ANTI-001 · **Maturity:** source-informed, not load-tested

A request times out and the caller retries without knowing if a remote
transaction committed. A timeout indicates uncertainty, not necessarily failure.

Symptoms include duplicate orders, duplicate charges, growing retry traffic
and conflicting business records.

Prefer stable operation IDs, bounded retries with backoff and jitter where
appropriate, explicit timeout budgets and status/reconciliation queries.
Do not retry permanent validation failures; escalate ambiguous outcomes.
Observe the business completion rate, not just transport success.

[Retry guidance](https://learn.microsoft.com/azure/architecture/patterns/retry)
and [circuit breaker guidance](https://learn.microsoft.com/azure/architecture/patterns/circuit-breaker)
explain resilience techniques and their limitations. Try the [packing
queue](../labs/retry-policy/README.md) to compare retry schedules under a
fixed outage. For a write that may have succeeded, use the [lost reply
case](../labs/order-confirmation/README.md). Neither measures overload.

In [the MCP timeout exercise](../labs/ai-observability/README.md#did-the-timed-out-tool-already-save-the-credit)
the same client symptom occurs on both sides of the commit. Check which
credit was on time before deciding what to tell the returns lead.
