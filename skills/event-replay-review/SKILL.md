---
name: event-replay-review
description: Review a proposed replay or backfill after a business event or change data capture schema changes. Use to separate missing approvals, unreadable records, duplicate deliveries and later revisions.
---

# Which records may we restore?

Start with the business fact the target should contain and who can certify
it. Identify a complete source list for the same closed period as the
target. Record the last included position for each feed or partition. A
newer live table can include later corrections. Without an agreed boundary
and an authoritative copy, report the gap and leave repair undecided.

Compare the source, received records and saved effects by stable business
key and revision. Check the unit as well as the value. Report each outcome
with the evidence and owner.

- For a missing approval, find a retained event or a certified record.
  Check whether repeating the write can trigger another external action.
- For an unsupported version or unexpected unit, preserve the record.
  Have the contract owner supply a mapping and test old and new examples.
- For CDC, identify the row transition that proves the fact. Account for
  drafts, snapshots, deletes and changes to column names or keys.
- Hold conflicting values for the business owner. Keep later records out
  of the closed batch and track them separately.

For a local lesson use [LAB-010](../../labs/event-replay/README.md).
Run `python3 tools/workbench.py demo replay --json` at the repository root.
Ask which of P2, P3 and P4 needs a backfill before revealing the answer.
Compare the old reader with the mixed reader before and after repair.
Then check the reopened register. Identify what breaks if P3 can be revised.

For a project review, deliver a proposed repair list, a separate hold list,
a cutoff per source, a repeat check and a stop condition. Name the owner
for each unresolved decision. Distinguish source evidence from assumptions
and the synthetic run. This review does not start a live backfill.
