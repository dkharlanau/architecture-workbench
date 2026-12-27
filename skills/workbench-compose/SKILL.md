---
name: workbench-compose
description: Combine Architecture Workbench pattern blocks into a proposed design and a decision record. Use when choosing recovery mechanisms or testing a change to an existing case.
---

# Build from a business rule

Read [the catalog](../../catalog.json) and the relevant cards. State the
operation, its stable key, the record that proves completion and its owner.
Mark unknowns. Treat a missing capability as an open question.

In the [decision inventory](../../decision-playbooks/decision-inventory.md),
select a proposal and try **Test in builder** where available. Keep any
reported gap in the draft. For a manual option, give the operator the
corresponding acceptance check. Confirm the deadline with the owner before
interpreting a late result as acceptable.

Run `python3 tools/workbench.py blocks`. Match the situation to
[case inputs](../../factory/cases.json) before borrowing a solution.
For a supported case use, for example,
`python3 tools/workbench.py compose orders PAT-003 PAT-002`.
Exit 1 with gaps is a useful design result. Name the missing input instead
of adding it as an assumption just to make the check pass.

For a deadline, identify the start event, the last acceptable write and
whether the boundary counts. Subtract processing time from the deadline.
Check when the next worker can actually start. Include queue delays and
retries where known. Keep missing values visible in the decision.

Try [the returns exercise](../../labs/return-deadline/README.md). Run
`python3 tools/workbench.py compose returns PAT-003 PAT-002`, then run
it again with `--due 10`. Keep both decisions. Explain why identical
inputs and final balances can produce different verdicts. Have the owner
decide whether a finish with zero spare time is acceptable. Only the
returns case has an automatic deadline check.

For a new case, draw each block with its inputs and outputs. Walk through
a repeat, a missing record and conflicting values. Compare the smallest
workable design with doing nothing, a standard feature or a manual check.
Include the cost of waiting and the person who owns unresolved work.

Return a short [decision record](../../templates/adr.md) and a diagram.
List the check that could disprove the choice and the trigger to revisit
it. Keep observations from the original lab separate from predictions about
any changed combination. A local write cannot prove a remote effect.
