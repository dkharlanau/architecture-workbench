---
name: workbench-grow
description: Run one improvement cycle in Architecture Workbench. Use to turn a learner question, failed demo, or ranked backlog item into a tested, reviewable local change.
---

# Improve one decision

Read [the catalog](../../catalog.json), [factory guide](../../factory/README.md)
and [backlog](../../BACKLOG.md). Use the business symptom to find related
work. Run `python3 tools/workbench.py cycle` at the project root and inspect
the next brief. A broken check takes priority when it affects the change.

Respect a named task. Otherwise choose the highest ranked feasible item.
If the request is for a plan, return a brief only. For an implementation,
work on one local change. Preserve unrelated work. If an external service
or human judgement is essential, explain that gap and finish the independent
checks. Never turn an unrun experiment into a success.

- Reproduce the gap on synthetic data. State the business rule, owner and
  observable outcome. Save a failing test where practical.
- Extend a matching artifact first. For a distinct problem register a stable
  ID, maturity, links and limitations. For a new block give its inputs,
  outputs, cost and a check. Review what happens when the block is removed.
- Run the targeted checks and then the full cycle. Compare results. Keep a
  short B2 explanation, one exercise and an honest limit.
- When all acceptance checks pass, move the completed ID from the active
  backlog to CHANGELOG.md with its evidence. Keep partial work open. Add a
  follow-up only for a new, observed gap. Rebuild to show the next brief.

Report the change, verification and remaining risk. Stop after this item.
Do not keep running new items, publish changes or claim human review.
