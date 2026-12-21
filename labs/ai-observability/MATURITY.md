# Assess observability readiness with evidence

**Decision:** a platform owner wants to know whether an AI workflow can be
observed and operated safely. A business owner wants to know whether it has
improved an outcome. Neither can be established from a dashboard alone.

This exercise uses fictional declarations. It is not an audit, certification
or assessment of an organization. A `met` answer is a claim that still needs
independent evidence; a `gap` is a declared missing capability; `unknown`
means there is not enough information. Do not put real prompts, identifiers,
customer data or evidence files into this synthetic format.

## Try the assessment

**Predict:** two checks are declared met, two have gaps and five are not
answered. Does that establish an overall maturity level?

```sh
python3 tools/workbench.py obs maturity labs/ai-observability/maturity-fixture.json
python3 -m unittest discover -s tests -p test_obs_maturity.py -v
```

The report shows **two declared met, two declared gaps and five unknown**.
Each of the nine checks states the evidence needed and a next check. The
summary has no score or maturity level. A declaration is not proof, and a
missing answer is not a failure. The command accepts only a bounded synthetic
JSON object with known check names and `met`, `gap` or `unknown` values;
omitted checks become `unknown`. Duplicate fields, arbitrary content and
non-synthetic inputs are rejected without printing their contents.

Copy [the fixture](maturity-fixture.json) to a disposable file and change a
fictional response to see how the report changes. The tool does not inspect
the event store, query a backend, verify claims or save the result. Use the
separate [doctor](README.md#read-the-doctor-report),
[coverage](README.md#measure-correlation-in-recorded-evidence) and
[backend verification](README.md#verify-ingestion-in-a-local-backend)
exercises to see what those tools actually establish.

## Use evidence in stages

The checks are a set of related questions, not an automatic ranking. A team
can have a strong control in one area and no evidence in another.

| Question | Evidence the owner needs | Example of a weaker claim |
|---|---|---|
| Is collection authorized and limited? | Approved scope, disabled and opt-in tests, a metadata policy and payload inspection. | An adapter is installed. |
| Does retention work? | A policy, tested expiry and an owner for blocked cleanup. | A retention setting exists. |
| Can operations be correlated? | Scoped identifiers, tested ambiguity handling and an independent expected-operation set. | Every recorded event has an ID. |
| Does data reach its destination? | A known synthetic event, observed exporter result and a query at the intended backend. | The exporter returned an acknowledgement. |
| Can the workflow tolerate failures? | A controlled outage, independent business-state check and documented recovery result. | A retry setting exists. |
| Is the outcome any good? | Versioned criteria, expected cases, execution outcomes and a responsible reviewer. | A task span ended successfully. |
| Is there business value? | Comparable human and AI-assisted observations, quality, costs and a business owner. | A synthetic run was faster. |

For an actual assessment, an authorized owner must select the scope, keep
evidence in an approved location, check its freshness and applicability, and
record disagreements. Treat a Workbench demo as evidence only for the exact
local synthetic conditions it ran. Document which owner will perform the next
check and the date or trigger for revisiting it. Do not copy confidential
evidence into the fixture.

The [metrics guide](AI-FACTORY-METRICS.md) defines possible denominators and
business-value methods. The [review skill](../../skills/observability-review/SKILL.md)
helps turn a declared gap into a concrete, safe next check. Human review,
production controls and business outcomes remain outside this exercise.
