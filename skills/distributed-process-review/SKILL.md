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

## When a completed step needs compensation

For a worked example use [Reservations](../../labs/reservation-recovery/README.md)
and run `python3 tools/workbench.py demo reservations --json` at the root.
Compare `before_intervention` with the last row of each run. Separate the
caller's last reply from the participant's ledger. During a lesson pause
at the lost reply before revealing the saved amount.

For each real step, name the original effect, the action that offsets it,
the key that makes a repeat safe, proof of completion and the owner while
the outcome is unknown. Check whether another order changed the balance.
A unique order ID only suffices here because the example permits one full
reversal per ledger. Challenge the design with two partial refunds.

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
