# Architecture Workbench

**Learn a concept. Break a system. Defend a decision.**

A practical architecture library for enterprise consultants, solution architects
and AI agents. The focus is not on collecting definitions but on turning a
recurring business problem into a reusable decision, experiment or tool.

Start with [an order that succeeds but is never confirmed](labs/order-confirmation/README.md).
The lab can be run with Python 3.10+ and SQLite from the standard library; no
cloud account, SAP installation, external packages or API key is required.

```bash
python labs/order-confirmation/lab.py
python -m unittest discover -s labs/order-confirmation -v
python tools/check_catalog.py
python tools/check_models.py
python -m unittest discover -s tests -v
```

## Workbench

| Area | Starting point |
|---|---|
| Runnable experiment | [Order confirmation](labs/order-confirmation/README.md) |
| Patterns | [Idempotent consumer](patterns/idempotent-consumer.md), [Transactional outbox](patterns/transactional-outbox.md) |
| Anti-pattern | [Blind retry](anti-patterns/blind-retry.md) |
| Decisions | [Reliable integration](decision-playbooks/reliable-integration.md) |
| Models | [Order confirmation architecture](reference-architectures/order-confirmation.md), [Order-to-Cash in C4, BPMN and ArchiMate](reference-architectures/order-to-cash/README.md) |
| Comparisons | [Synchronous calls vs asynchronous messages](technology-comparisons/sync-vs-async.md), [C4 vs BPMN vs ArchiMate](technology-comparisons/architecture-notations.md) |
| AI review skill | [Distributed process review](skills/distributed-process-review/SKILL.md), [Architecture model review](skills/architecture-model-review/SKILL.md) |
| Roadmap | [Upcoming experiments](ROADMAP.md) |

## For agents

Read [AGENTS.md](AGENTS.md) and [catalog.json](catalog.json) before applying any
pattern. Retrieve only relevant artifacts. Separate demonstrated behavior from
assumptions and unverified vendor-specific claims. Do not assume a lab is a
production implementation.

## Learning workflow

1. Choose a business failure, not a technology name.
2. Sketch the system and identify ownership and invariants.
3. Compare at least two viable options.
4. Reproduce a failure and test a corrective design.
5. Write a decision and explain it in two minutes.

All examples use synthetic data. No customer systems or confidential project
details are included. The workbench is an educational prototype, not a
production framework.

## Hands-on technology engineering

Start with the [technology learning path](technologies/README.md), [local API lab](labs/technology-api/README.md), [technology radar](radar/README.md) and [Factory workflow](factory/README.md). The goal is personal operational competence and reusable demos, not a catalog of definitions.
