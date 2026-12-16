# Workbench contributor and agent guide

Use professional, natural English. Prefer a concrete example and a diagram
over long lists of definitions. Do not claim real project experience or human
review without evidence.

## Retrieval and application

1. Read catalog.json and filter by business symptom, not product name.
2. Read the selected artifact and follow its references and limitations.
3. Identify missing requirements, business invariants and owners.
4. Compare alternatives; include doing nothing or using standard capabilities
   when appropriate. Treat SAP and vendor specifics as release-dependent.
5. Produce an ADR with assumptions, evidence, risks, decision triggers and
   acceptance checks. Never execute production changes from this library alone.

## Contribution contract

- Add one distinct artifact per real problem.
- State context, forces, alternatives, failure modes and applicability.
- Use primary documentation where available; link original sources and
  distinguish verified experiments from commentary.
- Add a machine-readable catalog entry with stable ID and maturity.
- A lab is tested only when commands were actually run; report limitations.
- Use synthetic data only. Redact identifiers, customer names and secrets.
- Run the catalog validator and relevant tests; do not silently alter evidence.
- Change history belongs in git and CHANGELOG.md.
