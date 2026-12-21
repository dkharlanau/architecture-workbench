# DEC-002 · How the Workbench grows

**Proposed · 20 December 2026 · Owner role — Workbench maintainer**

A learner should be able to explain a decision, change one assumption and
show what breaks. A maintainer should be able to challenge the result later.
We assume that a local checkout and Python 3.10 or later are available.
We use small, synthetic examples. We do not know how often people will use
the library or which skills help them most.

## Options

| Approach | What the learner gets | What the maintainer takes on |
|---|---|---|
| Keep the existing reading list | Easy access to individual topics | People must connect the examples and find missing tests themselves |
| Add a hosted service | Shared feedback and live sessions | Accounts, hosting, permissions and data retention |
| Build a local workshop | Repeatable demos, draft decisions and a ranked next task | Maintain block contracts, tests and a small generator |

Choose the local workshop for now. A block names what it needs and what it
can provide. A case supplies the available facts and the business goal. A
complete chain is a design proposal. Only a lab run provides observations.
Keep the two separate, even when the proposal seems obvious.

## Risks and checks

- The maintainer runs the checks before refreshing the workshop. A failed
  test must stop the build. Previous output may be stale.
- The case author removes a required block and verifies that the builder
  names the gap. Only combinations exercised separately in a lab may
  carry its evidence label.
- The presenter repeats a demo with no network and points to a limit.
  A pass says nothing about how much an audience learned.
- A local vote may move work within a priority. A vote is a preference.
  Only a reviewed change with evidence closes an item. The maintainer owns
  priorities and checks for duplicate work.

[The hosting lab](../labs/shared-sessions/README.md) tests what changes
when two facilitators need one current revision. It compares local drafts
with a shared storage contract. No public workshop service is running.

Consider a shared service if two teams need a common queue, private case
data or shared session history. The [returns lab](../labs/return-deadline/README.md)
exposed a limit of positive prerequisites. A complete chain can finish late.
WB-113 adds a simulated start, batch duration and deadline to this case.
Keep them with the case because the same blocks run on other schedules.
Revisit the model when a decision depends on contention between workers
or on several dependent deadlines.

Read the [baseline review](REVIEW.md), [factory guide](README.md) and
[backlog](../BACKLOG.md). The local [order](../labs/order-confirmation/README.md)
and [pickup](../labs/pickup-recovery/README.md) labs are the evidence for the
examples. There has been no production trial or measured learner study.
