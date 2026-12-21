---
name: architecture-model-review
description: Select appropriate modelling viewpoints and identify contradictions across business processes, software boundaries, and enterprise architecture dependencies.
---

# Architecture model review

Use this skill when reviewing a solution design or comparing BPMN, C4 and
ArchiMate views. Start with the business question, not the drawing tool.

## Inputs

System scope, named stakeholders, business process and success criteria,
available architecture models, their intended audience and known constraints.
If a model is missing, identify the gap rather than inventing it.

## Review steps

1. State the decision each view is meant to support. Check boundaries and
   abstraction level: a C4 container is not necessarily a deployment unit.
2. Trace business activities and outcomes in BPMN. Look for payment or
   delivery exceptions, ownership, handovers and terminal states.
3. Trace software responsibility in C4. A relation should have a meaningful
   direction and label. Do not put an external ERP inside a portal boundary.
4. Trace business roles and processes to application services, functions
   and components in ArchiMate. Treat technology dependencies separately.
5. Map stable IDs across models. Check that roles, systems, interfaces,
   data ownership and exception handling do not silently contradict.
6. State what each model omits. Ask what evidence or runtime tests would
   validate the solution. Mark proposed designs and vendor features as such.

## Output

- One-paragraph recommendation on viewpoints.
- Traceability table: business activity, owner, system, capability/service,
  failure mode, acceptance check, evidence or missing detail.
- Contradictions and decision impact; rank by business consequence.
- Minimal model changes and a short architecture explanation.

## Example and checks

Read [the Order-to-Cash model pack](../../reference-architectures/order-to-cash/README.md).
For an import review, follow [LAB-005](../../labs/model-import/README.md).
Use `python3 tools/import_review.py` for saved evidence. For fresh results
on a supported Mac run `./Run\ Model\ Import.command --no-open`.
Compare labels, owners and endpoints. Follow f-14 to the Finance handover.
State the limits of the C4 parse and separate practice edits from real changes.

Run `python tools/check_models.py` on this pack when local execution is
available. Passing the checker is not formal notation conformance or evidence
of production correctness. Never publish proprietary client models or suggest
unsupported SAP implementation details.
