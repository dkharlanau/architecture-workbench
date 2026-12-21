---
name: observability-review
description: Review missing, conflicting or duplicated agent telemetry. Use to identify what each observer proves, decide what remains unknown and plan a safe independent check.
---

# What does the evidence prove?

For a guided introduction, use the [hands-on learning path](../../labs/ai-observability/LEARNING-PATH.md).

Start with one decision an operator must make: for example, whether a tool
call is safe to retry. Ask for the expected action, deadline, owner and the
systems that can confirm the business effect. Use synthetic IDs in the
exercise. Do not request prompts, tool arguments, credentials or customer data.

Draw the evidence path: agent → adapter → local store → exporter → backend.
For each stage record the source, identity and scope, observation time,
what was actually checked and the owner of the next check. Distinguish a
configured exporter from an observed export and a backend query that found
the expected record. An acknowledgement at one stage is not proof of a
later stage. Mark unavailable evidence as unknown.

Ask the learner to predict the result of the [hook exercise](../../labs/ai-observability/README.md)
before running it from the Workbench root:

```sh
python3 tools/workbench.py obs hook-demo
```

Two sessions reuse one call ID. One result has no session. Compare the four
observations with the summary: one pair, one incomplete call and one
unlinked event. The two matched observations share a documented identity;
they do not prove success or a saved business effect. Do not join the
unlinked result by timestamp or tool name. If the command cannot run,
label the lab's output as a recorded example rather than a fresh test.

Now change the assumption: the caller timed out after sending a request.
Use [MCP timeout](../../labs/ai-observability/README.md#did-the-timed-out-tool-already-save-the-credit)
or the offline workshop to compare the client, server and ledger. A timeout
alone does not say whether a write happened. Before proposing a retry,
ask an authorized owner to check the receiving system by a stable business
key and confirm its duplicate-handling contract. Escalate if neither is
available. Do not send a live retry or modify telemetry configuration.

For a cost question, run:

```sh
python3 tools/workbench.py obs usage-reconcile labs/ai-observability/usage-overlap.json
```

Separate an operation seen by
two sources from a retry with its own ID. Treat unlinked and conflicting
observations as unknown. The fixture's IDs and prices are fictional, not
proof that a real SDK and gateway share an identity or billing model.

Return a short table of observations and unknowns, a diagram of the last
verified boundary, an owner and a safe next check. State one alternative
explanation and a condition that would change the decision. Label synthetic,
reported, inferred and directly observed facts. Do not infer successful
skill execution from reading a skill file, or claim a backend received data
unless a suitable query verified it.
