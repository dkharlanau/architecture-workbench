# Reliable integration decision playbook

**ID:** DEC-001 · **Maturity:** proposed checklist

Before choosing a broker, API or middleware, ask:

1. What business fact must eventually hold? Who owns it?
2. Which action is irreversible and who can compensate it?
3. What is the acceptable completion delay and failure budget?
4. If a response is lost after commit, how is the outcome discovered?
5. What identifies the operation? What happens when the ID is reused with
   different data?
6. Which components support durable intent, replay and error handling?
7. Who resolves aged exceptions and how do they reconcile them?

| Condition | Investigate | Reject or qualify if |
|---|---|---|
| Caller needs immediate validation | Synchronous request | Dependency outage cannot block caller |
| Eventually consistent notification | Durable asynchronous message | No owner for backlog or poison messages |
| Two independent writes must remain consistent | Outbox, reconciliation | No supported transaction boundary |
| Several steps may require undo | Orchestrated or choreographed saga | Compensation is not possible or is legally restricted |

Acceptance examples: duplicate delivery yields one local effect; lost
response is recoverable; aged exceptions are visible; conflicts are rejected.

Try [a cancelled reservation](../labs/reservation-recovery/README.md).
Compare what a person sees after a lost reply with what each system saved.
Check how another order changes the stock balance before choosing an undo step.

Write a [decision record](../templates/adr.md), with actual product capabilities
verified against release-specific sources.
