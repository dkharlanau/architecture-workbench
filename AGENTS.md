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

## Workshop and improvement cycle

- Start with [the manifesto](MANIFESTO.md) and the relevant symptom in the
  catalog. Use clear B2 English. A worked example should include a prediction,
  an observed result or a clearly marked assumption, and a limit.
- The [skill guide](skills/README.md) covers teaching, design, review, demos
  and one improvement cycle. Keep skill sources under skills/ and use the
  project links in .agents/skills/ for discovery.
- For requested development work, follow [the factory](factory/README.md).
  Respect a named item. For a general growth request, take one feasible item
  from the ranked backlog. Stop after the accepted change and its evidence.
- Run targeted tests before `python3 tools/workbench.py cycle`. The latter
  checks the catalog, models and test suites, then rebuilds .workbench/.
  Keep generated files, local votes and temporary logs out of the catalog.
