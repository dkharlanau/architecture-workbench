# Measure an AI factory without inventing outcomes

**Decision:** a platform owner wants to compare reliability and cost of two
AI-assisted workflows. A business owner wants to know whether either saves
time. Which evidence is sufficient to make those claims?

Choose a fixed period, population, timezone, workflow version and business
outcome before collecting data. A *task* is one agreed unit of work. A retry
is another attempt at that task, not automatically another task. A terminal
outcome needs an authoritative source and may be unknown. Record the owner,
version and provenance of every definition. The table below proposes
definitions; it does not imply this Workbench currently collects every input.

## Try an incomplete outcome cohort

**Predict:** ten fictional tasks are expected. Seven are confirmed successful,
one failed, and two have unknown outcomes. Is the success rate 70%, 90%,
or unknown?

```sh
python3 tools/workbench.py obs kpi-demo
python3 -m unittest discover -s tests -p test_obs_kpi.py -v
```

The command reports a confirmed-success fraction of **7/10 = 70%** and a
possible upper fraction of **9/10 = 90%**. The complete success rate is
`null`: the two unknowns could each succeed or fail. For a fixed, complete
cohort with correct and mutually exclusive outcome labels, the success rate
lies in that interval. If the expected cohort itself is incomplete, these are
not valid bounds for all work. With no tasks, the fractions are unknown, not
zero or 100%. All counts in this exercise are fictional aggregate inputs;
no production tasks or users were measured.

## Proposed KPI contracts

`N` means a count in the defined cohort and period. `distinct` requires a
stable, scoped identity. The source column states the *required* evidence,
not a guarantee that the current adapter supplies it. In every ratio retain
the numerator, denominator, period, provenance and unknown count. A zero or
unknown denominator produces an unknown rate. Do not add two observations
of the same operation from a client, server and gateway as three operations.

### Adoption

| KPI and formula | Required evidence and dimensions | Interpretation and limit |
|---|---|---|
| Active sessions = `distinct session IDs` with an observed activity | Session or activity event with scoped session ID; period, project, agent. | Recorded sessions only. Missing IDs, sampling and retention make the total incomplete; not a count of people. |
| Active projects = `distinct project IDs` with an observed activity | Project-scoped activity with a stable project ID; period, environment. | Requires an agreed project registry and privacy policy. An absent event is not proof of no use. |
| Skill adoption = `distinct eligible sessions with an explicit skill invocation / distinct eligible sessions` | Session registry, eligible population and direct invocation event; skill, version, project. | A skill read or discovery is not invocation. Missing session or invocation evidence makes the result incomplete. |
| Tool adoption = `distinct eligible sessions with an observed tool call / distinct eligible sessions` | Session registry and correlated tool invocation; tool, project, agent. | Counts recorded use, not benefit or successful effects; do not infer unknown tool names. |

### Reliability

| KPI and formula | Required evidence and dimensions | Interpretation and limit |
|---|---|---|
| Task success rate = `confirmed successful tasks / expected tasks` | Complete expected cohort and authoritative mutually exclusive terminal outcomes; workflow version, project, period. | Unknown outcomes make the exact rate unknown; report bounds only if the cohort is complete. |
| Tool error rate = `observed failed server requests / observed server requests` | Server-side request and terminal status; server, tool, version, period. | This is an observed rate, not all attempted calls. Client timeouts and server errors are different observations. |
| Exporter failure rate = `failed export attempts / export attempts` | Exporter attempt and result; exporter, destination class, interval. | An accepted export is not proof of queryable backend ingestion. Retries are attempts, not independent tasks. |
| Retry rate = `tasks with at least one retry / eligible tasks` | Expected tasks and correlated attempt numbers; workflow, error category. | Define whether internal gateway retries count; incomplete attempt telemetry biases the result. |

### Efficiency

| KPI and formula | Required evidence and dimensions | Interpretation and limit |
|---|---|---|
| Median task duration = `nearest-rank p50` of complete task durations | Start and end for the same task, using an agreed clock; workflow, version. | Report sample size and missing durations. Overlapping child spans must not be summed as elapsed task time. |
| P95 task duration = `nearest-rank p95` of complete task durations | Same evidence and dimensions as median, including a fixed time window. | A small or biased sample makes the percentile unstable; it is not a maximum or a service-level objective. |
| Tool calls per task = `distinct calls / eligible tasks` | Task cohort and scoped call IDs; workflow, tool. | Partial identities or duplicate reports make the value uncertain; report unlinked calls separately. |
| Cost per successful task = `all attributable cohort cost / confirmed successful tasks` | All attempt usage, dated price or provider billing, complete cohort and outcomes; model, workflow, currency. | Include failed attempts and retries. Missing usage, price, attribution or outcomes makes the total unknown. |

### Quality and coverage

| KPI and formula | Required evidence and dimensions | Interpretation and limit |
|---|---|---|
| Evaluation pass rate = `cases passing all required checks / expected evaluation cases` | Versioned dataset, checks and one outcome per expected case; workflow and evaluator version. | Missing cases are unknown, not failures. A synthetic fixture measures agreement with its labels, not user satisfaction. |
| Business-rule correctness = `cases satisfying the named rule / applicable evaluated cases` | Named, reviewed rule and applicable case outcomes; rule version, workflow. | A passing sample is not proof that every real decision is correct. Independent business review may be required. |
| Regression rate = `previously passing comparable cases now failing / comparable previously passing cases` | Matched case IDs, dataset and evaluator versions for two runs; workflow version. | Changed cases or checks are not directly comparable. Unknown results stay unknown. |
| Correlation identifier presence = `recorded eligible events with required IDs / recorded eligible events` | Valid recorded events and a documented identity contract; source, event type. | This describes recorded events, not the unobserved population. ID presence alone does not prove a correct link. |
| Trace completeness = `expected operations with verified observations / expected operations` | Independent expected-operation inventory, unique identity and trace observations; workflow and source. | Without an independent denominator, completeness is unknown; the local coverage command reports only observed link ratios. |

The local [coverage exercise](README.md#measure-correlation-in-recorded-evidence)
implements recorded-event identity and parent-link ratios. The
[diagnosis evaluation](README.md#check-a-synthetic-diagnosis) implements
fixture checks, not all the proposed KPIs above. The
[cost exercise](README.md#group-synthetic-usage) calculates fictional
estimates. Production adoption, task outcomes and business savings are not
available from these exercises.
Use the [maturity exercise](MATURITY.md) to identify which evidence is still
needed before making a readiness claim.

## Measure business value separately

1. Agree on the same task definition, quality standard and start/end points
   for a human baseline and the AI-assisted process. Include review, waiting,
   corrections and failed attempts, not only model response time.
2. Collect an authorized sample of comparable work and record exclusions,
   workflow versions, period and uncertainty. Prefer a controlled or matched
   comparison; disclose selection effects and changes in task difficulty.
3. Calculate time difference per comparable completed task. Separately measure
   rework and business-rule correctness using agreed definitions. Convert time
   to money only with an agreed rate and include model, platform and review
   costs. Avoid treating a cost estimate as a provider invoice.
4. Report sample size, distribution, missing cases, quality and confidence
   alongside any estimate. A time difference alone does not establish causal
   savings, and a synthetic example cannot establish human productivity.

The business owner decides whether the sample is sufficient and what would
change the decision. This repository has no observed human baseline or
user-satisfaction study; `business_savings` therefore remains `null`.
