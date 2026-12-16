---
name: distributed-process-review
description: Review enterprise workflows that cross application boundaries for consistency, duplicate effects, recoverability and operational ownership.
---

# Distributed process review

Use when a business operation crosses independent systems or transactions.

## Inputs
Process narrative, system boundaries, business invariants, available interfaces,
latency target and any existing state or error handling. If missing, state
assumptions and ask focused questions.

## Steps
1. Model the happy path and actors; identify local commit boundaries.
2. For each boundary simulate a timeout before commit, after commit, duplicate
   delivery, out-of-order delivery and a permanent downstream failure.
3. Identify stable operation keys, irreversible actions and recovery owner.
4. Read the integration decision playbook and relevant pattern cards.
5. Compare at least two approaches. Separate generic patterns from verified
   product features. Do not assume atomic cross-system transactions.
6. Produce a concise ADR, acceptance tests, monitoring and unresolved decisions.

## Output
- Business invariant and assumptions.
- Failure matrix: trigger, visible symptom, business impact, recovery, owner.
- Options and recommendation with trade-offs.
- Acceptance checks, sources and evidence gaps.
- A two-minute explanation a solution architect can defend.

## Guardrails
Never assert production safety from the SQLite lab. No production credentials,
customer identifiers, or proposed irreversible execution. If evidence is
insufficient, mark the recommendation conditional. For SAP specifics verify the
actual S/4HANA edition and release in authoritative documentation.
