# Architecture Workbench

**Learn a concept. Break a system. Defend a decision.**

## Start with the decision in front of you

Double-click [Open Workbench.command](Open%20Workbench.command) on a Mac
to check the labs and build the **Decision inventory**. For quick access
after a successful build, reopen `.workbench/index.html` directly.
The page works offline. Rebuild after changes to refresh the evidence.

Type **no receipt**. An order exists, but the customer is still waiting.
Will retrying the order send the missing confirmation? Make a prediction,
then **Open demo** or **Reveal result**. Choose a proposal, add your
reasoning and **Save decision**. Each option has its own acceptance check.

Try **late refund** next. The [two-minute walkthrough](decision-playbooks/decision-inventory.md)
shows how a different deadline changes the decision. **Skill prompt and sources**
gives you a question to copy into a project session and a way to check the answer.

```sh
python3 tools/workbench.py find no receipt
python3 tools/workbench.py find late refund
```

## Where should a shared session live?

Two facilitators edit the same decision. One save reply disappears.
Open **Hosting** or run `python3 tools/workbench.py demo hosting` to compare
[three operating models](labs/shared-sessions/README.md). Change the sharing
rule and the cost of support. Use the [hosting review skill](skills/hosting-review/SKILL.md)
to challenge the recommendation.

## Does an alert survive a restart?

The monitor restarts one minute before a deadline. Open **Alerts** or run
`python3 tools/workbench.py demo alerts`. Compare [three clocks](labs/order-confirmation/ALERTS.md)
and use the [alert review skill](skills/alert-review/SKILL.md) to explain
what a missing reply tells you about the customer’s order.

## Who may release this order?

Sales has a signed token with both scopes. The order service still refuses
to release R17. Predict which check failed in **Order access**, or run
`python3 tools/workbench.py demo access`. The [guide](labs/order-access/README.md)
explains the trust boundaries. Use the [review skill](skills/access-policy-review/SKILL.md)
to test a different service.

## Did both agent calls finish?

Two sessions reuse a tool ID. One result loses its session. Run
`python3 tools/workbench.py obs hook-demo` and decide what you can prove.
The [AI observability lab](labs/ai-observability/README.md) also connects
Codex to two local MCP servers and checks what survives a restart.
Start with its [hands-on learning path](labs/ai-observability/LEARNING-PATH.md)
to practise interpreting traces, retries, skill events, cost and quality.
Use the [observability review skill](skills/observability-review/SKILL.md)
to separate missing telemetry from a failed business action.
Open **AI observability** in the workshop for an overview of the separate
synthetic timeout, cost and diagnosis examples.

Open **MCP timeout** to investigate two callers with the same symptom.
Reveal the server observations and reopen each ledger before retrying.
The [credit exercise](labs/ai-observability/README.md#did-the-timed-out-tool-already-save-the-credit)
includes a fresh local MCP run and an offline replay.

## Which pickup needs a backfill?

One approval never arrived. Another arrived in a format the old reader
cannot understand. Open **Replay** or run `python3 tools/workbench.py demo replay`.
The [warehouse exercise](labs/event-replay/README.md) compares business events
with database row changes. Use the [replay review skill](skills/event-replay-review/SKILL.md)
to defend the boundary of a repair.

## Can an old till still place an order?

Try **API contracts** in the workshop. Predict which server accepts both
versions of an order, then check a retry after an upgrade. The
[order API guide](labs/order-contracts/README.md) includes three OpenAPI
files, a migration plan and an [API review skill](skills/api-contract-review/SKILL.md).
Run `python3 tools/workbench.py demo contracts` for a fresh comparison.

## Can we close a cancelled order?

The carrier refuses R-17 after the customer pays €120. A second order
already holds one unit. Open **Reservations** or run
`python3 tools/workbench.py demo reservations`. The
[recovery exercise](labs/reservation-recovery/README.md) lets you compare
a manual checklist with an automated saga. Decide when it is safe to close
the case after a refund reply goes missing.

## When should retries stop?

Three packing tasks, eight seconds and ten calls. Would you keep trying
or pause the queue? Run `python3 tools/workbench.py demo retries` or open
**Retry lab** in the workshop. Change the deadline and check whether your
choice still works. The [three-minute exercise](labs/retry-policy/README.md)
includes a worked trace and a [retry review skill](skills/retry-review/SKILL.md)
for applying the decision to your own service.

## Fifteen arrows and one dangerous word

A payment is disputed. After a model import, the diagram still has 15 arrows.
Can you prove the unpaid invoice stays open? Try **Model lab** in the workshop,
or [run the three tools on a Mac](Run%20Model%20Import.command). The
[import guide](labs/model-import/README.md) shows how to inspect your own copy.

## The missing minute · Run your own incident

At 09:42 a greenhouse sensor sends 21.5 °C. The device team has a receipt.
The dashboard has a gap. Can both teams be right?

On an Apple silicon Mac with Homebrew, OpenSSL 4, uv and Python 3.10+, double-click
[Run Sensor Lab.command](Run%20Sensor%20Lab.command). It installs the lab,
starts Kafka, HiveMQ CE and RabbitMQ, runs 18 experiments and opens your results.
[Follow the setup and troubleshooting guide](labs/sensor-handoff/README.md).
Try the incident challenge before reading the traces. Ask the assistant to
use [$sensor-lab](skills/sensor-lab/SKILL.md) to challenge your explanation.
EMS is a separate test plan.

## Open your first workshop

On a Mac, double-click [Open Workbench.command](Open%20Workbench.command).
Or run the following command from the project folder and open the generated
`.workbench/index.html` in your browser.

```sh
python3 tools/workbench.py cycle
```

You need Python 3.10 or later with SQLite. The workshop works offline with
the standard library. It uses synthetic data. The browser shows the results
of the last local SQLite run. **Sensor lab** replays [saved broker evidence](labs/sensor-handoff/README.md). You can copy the single HTML file for an offline demo.

| Time | Try this | What you should be able to explain |
|---|---|---|
| 3 minutes | Open **Sensor lab**. Compare early acknowledgement and retry. | Where a reading disappears between HiveMQ and Kafka. |
| 5 minutes | Choose a [Skill Byte](skills/BYTES.md) and try its command. | How to configure a skill and check the result. |
| 3 minutes | Open **Reservations**. Compare the refund ledger with the caller's reply. | Why a recorded refund can leave a case open. |
| 3 minutes | Open **Orders**, predict the outcome and reveal the results. | How two delivery attempts can leave one confirmation. |
| 5 minutes | Open **Orders**, then **Build a solution**. Remove the outbox. Add reconciliation. | Why a daily comparison may work if the customer can wait. |
| 5 minutes | Open **Pickups**. Find the missing task and the disputed quantity. | Why three IDs can still mean only two correct records. |
| 5 minutes | Open **Returns**. Keep the same two credits and change the deadline. | Why the right final balance can hide a late credit. |
| 2 minutes | Use **Save decision**. Tell a colleague when you would change it. | The owner, the main risk and the next acceptance check. |

For a second question, open **Extra demo** below the order results. At minute
six both confirmations exist. Why is the alert still open?

## Can you defend your decision?

Choose **Defend a decision** or open `.workbench/defence.html` before
looking at the examples. Lock a first answer, respond to a surprise constraint
and compare your reasoning with a guided revision. For a teaching demo, use
`.workbench/examples.html` with a separate case. See the
[lesson](exercises/decision-defence/README.md) and
[reusable scorecard](exercises/decision-defence/scorecard.md).

## What if two workers receive the same request?

Open **Two workers** or run `python3 tools/workbench.py demo race`.
Pause when both workers see an empty register. Compare the three write
rules, then give the workers different quantities. The [race lab](labs/worker-race/README.md)
explains why one saved row can still need a decision.

## Can we release pickup P3?

Open `.workbench/pickup-demo.html` or select **Release P3** in the workshop.
Try to approve the correction as a picker. Then follow the warehouse
lead’s decision and retry after a restart. Compare the four messaging options
beside the history. The [three-minute script](labs/pickup-recovery/README.md)
explains what to ask at each step.

## Can the right balance still be late?

Open [the returns exercise](labs/return-deadline/README.md) or run
`python3 tools/workbench.py demo returns`. Two returns share one order.
The relay starts at minute one and the scan starts at eight. Both batches
take two minutes. Which one meets a five-minute promise? In
`.workbench/returns.html` try a ten-minute limit and save the decision.

## Build with four blocks

| Business question | Block | What it needs |
|---|---|---|
| Who remembers unfinished work? | [Transactional outbox](patterns/transactional-outbox.md) | Save the order and the intent together. A relay sends the intent later. |
| What if the same request returns? | [Idempotent consumer](patterns/idempotent-consumer.md) | A stable ID and a local write that can recognise repeats. |
| Who finds work that never arrived? | [Reconciliation](patterns/reconciliation.md) | Two lists for the same period and a way to match them. |
| Who decides when the values disagree? | [Exception register](patterns/exception-register.md) | A visible conflict and someone responsible for it. |

```text
Orders     Save order + intent  →  Deliver again  →  Record one confirmation
Pickups    Compare both lists   →  Restore P2     →  Keep one task
                                ↘  Disputed P3   →  Ask the warehouse lead
Returns    Find two approvals   →  Check each ID  →  Compare credit times with the deadline
```

All three cases reuse a receiver that recognises repeats. The key changes
with the business operation. Two returns can share an order ID. A disputed
quantity still needs an owner, and a deadline needs a separate time check.

## Work from the terminal

```sh
python3 tools/workbench.py find missing pickup
python3 tools/workbench.py blocks
python3 tools/workbench.py demo orders
python3 tools/workbench.py demo pickups --json
python3 tools/workbench.py compose orders PAT-003 PAT-002
python3 tools/workbench.py compose returns PAT-003 PAT-002 --due 10
python3 tools/workbench.py next
```

Try `python3 tools/workbench.py compose orders PAT-002`. The command reports
the missing delivery mechanism and exits with code 1. A complete set of
inputs only means the blocks fit the stated assumptions. Returns also checks
the simulated finish time. Each lab labels the combinations it exercises.

## Choose your route

| Goal | Start here |
|---|---|
| Find a case quickly | [Decision inventory and worked example](decision-playbooks/decision-inventory.md) |
| Understand the project | [Manifesto](MANIFESTO.md) · [Project review](factory/REVIEW.md) |
| Practise | [Order confirmation and delay](labs/order-confirmation/README.md) · [Pickup recovery](labs/pickup-recovery/README.md) · [Blind retry](anti-patterns/blind-retry.md) |
| Make a decision | [Reliable integration](decision-playbooks/reliable-integration.md) · [Decision template](templates/adr.md) · [Calls or messages](technology-comparisons/sync-vs-async.md) |
| Explain a system | [Order diagram](reference-architectures/order-confirmation.md) · [Order-to-Cash models](reference-architectures/order-to-cash/README.md) · [Compare notations](technology-comparisons/architecture-notations.md) |
| Explore messaging | [Kafka, TIBCO EMS, RabbitMQ and HiveMQ](projects/messaging-platforms/README.md) |
| Practise technologies | [Technology learning path](technologies/README.md) · [Local order API](labs/technology-api/README.md) · [Technology radar](radar/README.md) |
| Work with an assistant | [Fourteen skills and example prompts](skills/README.md) |
| Improve the library | [Factory guide](factory/README.md) · [Roadmap](ROADMAP.md) · [Open backlog](BACKLOG.md) |

Contributors can start with [AGENTS.md](AGENTS.md) and
[the catalog](catalog.json). Use the business problem to find a card.
Check product features for the intended version. A local experiment cannot
establish production reliability or customer outcomes.
