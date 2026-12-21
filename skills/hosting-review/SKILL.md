---
name: hosting-review
description: Compare local files, a self-managed container and a managed service when teams share session history. Use for deployment choices involving competing edits, process replacement, recovery ownership or operating costs.
---

# Which copy can the team trust?

Start with one shared operation and the roles that perform it. Ask whether
a designated editor can merge separate copies. If the team needs a common
revision, identify the authority that accepts a write and how the next
reader finds it.

For each option, draw the boundary between compute and storage. Mark who
can read, who can change, where data may live and who restores it. Include
the existing workflow and an approved shared tool if one is available.
Exclude options that cannot meet a hard requirement before comparing cost.

Use one synthetic history throughout. Two editors read the same revision.
Lose the first save reply and replace the process. Retry the exact request.
Submit the other editor's stale draft and check the saved history. Change
the storage path to an empty one. Ask which backup would restore the last
accepted edit and how much work the team can afford to lose.

For a local rehearsal, follow [LAB-012](../../labs/shared-sessions/README.md)
and run `python3 tools/workbench.py demo hosting`. Change the hourly rate
and the sharing requirement. Keep the SQLite process run, local Worker
emulation, optional Docker run and any real platform evidence separate.
Do not deploy or read private sessions as part of a design review.

Return a decision table with setup, recovery, ongoing work, first-year cost
and evidence limits for every option. Name the owner of restore drills and
an assumption that changes the recommendation. Label unmeasured time, fees
and usage as estimates. If totals are close, identify the next measurement
that could separate them.
