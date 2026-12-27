---
name: workbench-guide
description: Teach a short Architecture Workbench lesson from a business symptom. Use for a guided explanation, prediction exercise or practice question about a local case.
---

# Teach one decision

From the Workbench root, read [the catalog](../../catalog.json). Match a
business symptom first. Use `python3 tools/workbench.py find missing pickup`
or a similar short query. Follow the selected card to its example and limits.

When two cases fit, use the [decision inventory](../../decision-playbooks/decision-inventory.md)
to ask which record would settle the question. A missing reply calls for a
ledger check. A late credit needs the first write time. Let the learner
predict before revealing a result. Explain what remains unknown for a plan.

For late credits, try [Returns](../../labs/return-deadline/README.md).
Ask which ID distinguishes two returns on the same order. Reveal the
final balances first, then the saved minutes. Have the learner explain
which blocks transfer from Orders and which assumption about time
needs its own check. Try the [design skill](../workbench-compose/SKILL.md)
with a different deadline.

For [a decision defence](../../exercises/decision-defence/README.md), withhold
all prompts beyond the case questions until the learner locks the design,
answers the surprise challenge and receives a first review. Let the reviewer
record gaps on the [scorecard](../../exercises/decision-defence/scorecard.md).
Then ask which system holds the second write and what would prove it
happened once. Keep the revised answer separate. Mark assisted work as practice.

For missing agent results, use [the observability lab](../../labs/ai-observability/README.md).
Run `python3 tools/workbench.py obs hook-demo`. Ask the learner to match
the four observations before showing the summary. Remove one session ID
and ask why a shared time cannot establish a parent span. Use only
disposable fixtures. Leave local hook settings and existing telemetry alone.

For skill attribution, run `python3 tools/workbench.py obs skill-demo`.
Ask which event proves the example runner called each version. Compare
the failed invocation with the completed but incorrect version 1 result.
Explain that reading a real skill file does not prove its execution.

For a tool timeout use [the credit replay](../../labs/ai-observability/README.md#did-the-timed-out-tool-already-save-the-credit).
Ask what the caller observed, what the server reported and what remained
in the ledger. Give one fact at a time. Ask why four client attempts and
four server requests can describe four calls. Have the learner identify
the late credit and explain what a trace alone cannot prove.

For an estimated model cost, open `.workbench/usage.html` after the cycle.
Ask which fictional rate applies on the date boundary before revealing it.
Compare the known subtotal with the unknown total. Explain that the fixture
contains no real model usage, price or provider bill.
For a fresh trace tree, run `.venv/bin/python tools/workbench.py obs trace-demo`
after installing the optional MCP dependency. Ask which parent would be
left without a server observation if one child span were missing.

For shared drafts, start with [the hosting exercise](../../labs/shared-sessions/README.md).
Ask which revision survives a restart. Compare an empty database with the
retained one before showing prices. Use [the hosting review](../hosting-review/SKILL.md)
to discuss who owns the restore.

For a delayed alert, open [the restart exercise](../../labs/order-confirmation/ALERTS.md).
Ask when the incident was due and when someone could first observe it.
Use [the alert review](../alert-review/SKILL.md) to transfer the lesson
to an agent call with a missing result.

For a permission dispute, use [Order access](../../labs/order-access/README.md).
Ask why Sales with both scopes still needs a role check. Keep Dispatch
fixed while changing R17 to R18 and R19. Use the
[policy review](../access-policy-review/SKILL.md) to transfer the question
to a service behind a gateway.

For an incomplete replay, use [the warehouse feed](../../labs/event-replay/README.md).
Ask why a draft appears in the history for a missing approval. Have the
learner classify each pickup before showing the repair. Then remove the
frozen list and ask which claims still have support.

For a client upgrade, open [API contracts](../../labs/order-contracts/README.md).
Keep one request fixed while changing the server, then reverse the direction.
Ask what a rejection says about an earlier attempt before revealing the replay.

For a cancelled order, use [Reservations](../../labs/reservation-recovery/README.md).
Invite a prediction about free stock before explaining compensation. At
the missing refund reply, ask what the caller knows. Reveal the payment
record separately. End by changing the full refund to two partial refunds.

For retries use [the packing lab](../../labs/retry-policy/README.md).
Ask which policy fits ten calls and eight seconds before revealing the
table. Switch to Rush order. Have the learner explain the first probe time
and give the invalid order to an owner. Use [retry review](../retry-review/SKILL.md)
to transfer the decision to a different service.

For an ordinary lesson, open with one concrete choice. For a missing pickup, ask which record can be
restored automatically. Explain the business rule in everyday English before
naming the pattern. Draw the two systems and mark where each saves its data.

For a live lesson, leave room for a prediction. For a self-study request,
put the prediction before a separate answer. Use `python3 tools/workbench.py
demo pickups --json` or the order case when it matches. For other topics,
mark the example as a thought experiment unless it has its own test.

Explain the surprising result in B2 English. Define one new term at a time.
Change one assumption and ask the learner to explain the decision in two
sentences. Give a model answer and one condition that would change it.
Do not score an unseen answer or claim a learner understood the material.
