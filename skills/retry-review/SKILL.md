---
name: retry-review
description: Review when a caller should retry a failed business operation. Use the packing lab to compare deadlines, request limits, circuit breakers and who recovers unfinished work.
---

# Decide whether to send again

Start with the operation the receiver saves. Establish its stable ID, the
deadline, the allowed traffic, who can check the saved result and who can
correct the input. Identify every layer that retries. If the client tries
three times and the gateway makes three attempts per call, allow for up to
nine downstream requests per operation. Label missing facts as assumptions.

Classify each failure before tuning delays.

- A confirmed rejection before the write can be retried within the budget
  if the cause is temporary.
- A permanent input error goes to the owner for correction. Stop that ID.
- A lost reply leaves the write uncertain. Check the result by ID and the
  receiver's [duplicate handling](../../patterns/idempotent-consumer.md).
  Without a safe replay contract, send the case to reconciliation.

For a lesson, invite a prediction before revealing results. From the project
root run both examples in [LAB-007](../../labs/retry-policy/README.md).

```sh
python3 tools/workbench.py demo retries --json
python3 tools/workbench.py demo retries --outage 1 --deadline 2 --json
```

Compare each policy with one attempt. Count requests separately from saved
IDs. Inspect the probe times and the single rejection of D. Explain why the
preferred policy changes. If no policy qualifies, leave the gap visible.
If you cannot run the commands, label the guide's results as recorded.

For an uncertain write, open **MCP timeout** in the workshop. Follow
[the credit exercise](../../labs/ai-observability/README.md#did-the-timed-out-tool-already-save-the-credit).
With the optional SDK, run `.venv/bin/python tools/workbench.py obs credit-demo`.
Ask what the caller can prove before showing the server spans. Within each
trace match the server parent to the client attempt. Compare the first
saved minute with the deadline. Reopen the ledger before discussing a
retry. If the parent is missing, report the gap. Never pair calls by time
alone. Identify the owner who can check the actual business record.

For a project review, return a short decision for the operator with a stop
rule, pending IDs or a way to find them, an owner and a trigger to revisit.
Give one test for a known rejection and another for a lost reply. Distinguish
the simulated timings from any project measurements. This skill reviews a
policy without sending a live retry.
