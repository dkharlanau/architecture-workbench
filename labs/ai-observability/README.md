# Did both tool calls finish?

**LAB-006 · Local AI observability · Synthetic exercises**

New to the lab? Follow the [hands-on learning path](LEARNING-PATH.md), then
return here for the detailed integration and operating exercises.
For a source-backed comparison of instrumentation, gateways and backends,
see [technology choices](TECHNOLOGY-CHOICES.md) or run
`python3 tools/workbench.py obs capabilities`.
For coding-agent hooks, telemetry and MCP differences, see
[agent integrations](AGENT-INTEGRATIONS.md) or run
`python3 tools/workbench.py obs inspect`.
For definitions and a synthetic unknown-outcome exercise, see
[AI factory metrics](AI-FACTORY-METRICS.md).
For a synthetic evidence-oriented readiness exercise, see
[observability maturity](MATURITY.md).

Two sessions each report a tool call named `call1`. Two results arrive.
One result names session A. The other has no session ID. Would you tell
the operator that both calls finished?

## Try this first

Run from the repository root with Python 3.11 or newer. These commands
use disposable databases. They leave your project settings alone.

```sh
python3 tools/workbench.py obs doctor
python3 tools/workbench.py obs demo
python3 tools/workbench.py obs hook-demo
```

The doctor lists detected executables, selected configuration names and
project hook registrations. Presence alone says nothing about successful delivery.
Before running the first demo, predict how many spans a successful task
will create and whether a timeout means the task must fail. The demo calls
two local functions, `validate_message` and `select_rule`, followed by a
deterministic mock provider. Its fixed control flow creates four v1 spans:
one task, two tools and one mock model call. It saves them in a disposable
SQLite database, rejects a repeated event ID and reopens four records.
Each child has the task's span ID as its parent. The hook demo has less
information.

Now predict what should happen if an event is sent again with the same ID
but a different status. An identical replay is a no-op; a different payload
with the same ID is an integrity conflict. The demo tries both and reports
`duplicate_inserted: false` and `conflicting_duplicate_rejected: true`.
After reopening the database, the original event is still present. The
comparison uses the validated, normalized JSON record, so changing JSON key
order alone is not a conflict. This does not detect the same operation
reported under two different IDs; that needs a defensible correlation rule.

The output's `workflow.steps` names the functions that completed; the
stored events contain generic operation types, not function names or
payloads. Durations are measured locally in whole milliseconds and may
round to zero. The mock reports fictional counts of 120 input and 24 output
tokens: they are not tokenizer measurements or a bill. A second exercise
injects an immediate timeout and succeeds on retry. It reports two model
spans, but the total usage is unknown because the failed attempt supplied
no count. A third exercise makes the event writer raise an error; the
synthetic diagnosis still succeeds and the recording failures are counted.

This is a fixed offline workflow, not an autonomous agent or a real model
request. It does not test a network timeout, an external backend, real model
usage or every possible storage failure. The diagnosis shown in the output
is a synthetic allowlisted result; event records do not contain the input,
tool outputs or error text. For the implementation and focused tests, see
[the offline workflow](../../tools/obs_agent.py) and
[its tests](../../tests/test_obs_agent.py).

| Arrival | Session | Tool ID | Event | What can we say? |
|---|---|---|---|---|
| 1 | A | call1 | Before | A started a call. |
| 2 | B | call1 | Before | B started another call. |
| 3 | A | call1 | After | A has a matching result. |
| 4 | Unknown | call1 | After | We cannot assign this result. |

**Observed in the hook demo** — one paired call, one incomplete call
and one unlinked event. The demo sends synthetic JSON to four separate
hook processes and reopens the same temporary SQLite file. A pair means
the two observations agree. The tool could still have failed.

A **trace** connects operations through explicit IDs. A **span** describes
one operation. A **hook** reports a point in an agent's lifecycle.
Two hook reports do not necessarily contain enough evidence to build a span.
Use the [observability review skill](../../skills/observability-review/SKILL.md)
to practise matching evidence and deciding on a safe next check.

```mermaid
flowchart LR
  A[Codex or Claude hook] --> B[Check opt-in and working directory]
  B --> C[Allowlist fields and replace IDs]
  D[MCP client with traceparent] --> E[Synthetic business tools]
  E --> C
  C --> F[(Local SQLite)]
  F --> G[Hook timeline]
  F --> H[Read-only MCP summary]
  I[Optional foreground cleanup] --> F
```

Each demonstration gets its own store. Only explicitly enabled adapters
in the same checkout share a persistent store. A hook and a server request
can describe the same work. Counting both would inflate the request count.

## Interrupt a task after a tool finishes

An operator sees a tool record but no task record. Did the task fail, or
is the evidence incomplete? Predict the records that will survive when a
process is killed while its task is still open, then run:

```sh
python3 tools/workbench.py obs interruption-demo
python3 -m unittest discover -s tests -p test_obs_interruption.py -v
```

```mermaid
flowchart LR
  A[Start task] --> B[Finish validation tool]
  B --> C[(Commit child span)]
  C --> D[Kill worker before task closes]
  D --> E[Reopen temporary store]
  E --> F[Child observed; parent missing]
```

The comparison run stores four finished spans with no missing parents. In
the interrupted run, the parent waits until a separate worker has committed
one tool span, then forcibly stops and reaps that worker. Reopening its
database shows one tool span whose parent is absent. The task outcome is
`unknown`; a missing task record does not establish a failed business
operation. This recorder writes spans at completion, so an open task has no
saved terminal span when the process is killed. The two databases and
worker are disposable and do not touch the checkout's event store.

This tests a deliberate process kill at one controlled point, not a power
loss, disk failure, automatic recovery, a real agent or an external backend.
To decide whether to retry a real task, check the business system for side
effects and use an idempotency strategy; the missing span cannot answer that
question on its own.

## Open the evidence overview

Run `python3 tools/workbench.py cycle` and open
`.workbench/observability.html`. The page brings together three **separate**
synthetic sources: the recorded MCP timeout exercise, fictional model
usage and prices, and the diagnosis evaluation fixture. Select workflow A
or B to inspect execution and diagnosis checks. The cards link to the
timeout and pricing exercises and the observability review skill.

Predict whether the known cost subtotal is the full total. One fixture call
has no matching price, so the complete total remains unknown. Workflow A
also has an unknown check score because one answer is missing; workflow B
matches the fixture. The MCP client and server counts describe the same
requests and must not be added. These examples do not describe a single
task and should not be combined into a cost-per-success metric.

The standard generated page does not read the local event store or query a
backend. Production sessions, outcomes, costs and delivery status therefore
remain unknown. The quality results compare fictional answers with fixture
labels; they do not measure user satisfaction or a real model. The
[workshop generator](../../tools/workshop.py) rebuilds the overview JSON
from the source fixtures on each successful cycle.

### Add an explicit local snapshot

An operator can choose to generate a private page from the checkout's
allowlisted local store:

```sh
python3 tools/workbench.py obs dashboard
```

Open the reported `.workbench/observability-local.html`. The command first
validates a read-only snapshot of all stored rows, including expired rows,
then aggregates only unexpired events. The page shows source counts,
observed source-scoped session keys, hook pairing states, synthetic MCP
client and server summaries, and directly instrumented synthetic skill
lifecycle counts. Missing session IDs and unlinked observations stay
visible. No event IDs, session pseudonyms, timestamps from events, prompts,
arguments or payloads are written to the page. Synthetic fixture cards
remain separate from the local snapshot.

Predict what happens if an expired row contains an unapproved field. The
[test](../../tests/test_obs_dashboard.py) inserts such a synthetic row:
the command fails and leaves any previous page untouched. The same applies
to an unreadable or inconsistent store and the export's 5,000-row limit.
The page records its generation time and does not update itself. Re-run
the command to replace it after a successful check; a later failed run can
leave an older page in place. The standard workshop cycle does not refresh
or remove the local snapshot.

On this Mac, the generated page is restricted to the current user by file
permissions. Aggregate counts still reveal activity patterns; backups or
copies may remain after event retention removes source rows. An empty local
store is not proof that no work happened. The snapshot does not query a
backend, inspect remote agents or establish production coverage, costs,
task outcomes or successful real skill execution.

### Measure correlation in recorded evidence

Predict what a 100% link rate would prove if an entire tool call was never
recorded. Run the synthetic tests first, then inspect an authorized local
store if you have one:

```sh
python3 -m unittest discover -s tests -p test_obs_coverage.py -v
python3 tools/workbench.py obs coverage
```

The report's hook denominator is the number of **recorded hook tool
events**, excluding session lifecycle events. `session_identity` counts
those with a session ID. `call_identity` counts those with both session and
call IDs. The separate call states identify paired, incomplete, ambiguous
and unlinked observations; a pair does not prove a successful effect.

For synthetic MCP spans, the denominator is recorded server spans. A
server parent is `resolved` only when one recorded client span in the same
trace has the referenced ID and the same tool. Other observations are
classified as `missing_parent`, `unobserved_parent`, `conflict` or `ambiguous`.
`clients_without_resolved_server` counts recorded client attempts without
a unique resolved server link. `fully_linked_observed_traces` counts traces
where all recorded clients and servers have resolved links. It does **not**
prove that no spans are missing, or that a client and server count can be
added as separate calls. Multiple distinct server spans may refer to one
client.

In the synthetic test, two of three hook tool events have session and call
IDs. One of five server spans has a resolved parent; the other four exercise
the four unresolved states. A zero denominator produces `null`, not 0% or
100%. Total expected operations remain unknown, so neither ratio is overall
instrumentation coverage. Missing observations, sampling and expired data
can all change the result.

The command reports the configured retention window and validates a read-only
snapshot, including expired rows, before returning aggregate counts without
IDs or payloads. Invalid data blocks the
report. An opt-in `obs dashboard` snapshot includes the same coverage, and
the read-only MCP server exposes `inspect_telemetry_coverage` with a
structured schema. No remote backend, real agent completeness or production
coverage is inferred.

For a timing exercise, use [the order watch](../order-confirmation/ALERTS.md).
Decide which clock would make sense for session B and what evidence
you would need before retrying a tool with a business effect.

## Read the doctor report

Use the default command for JSON or request a readable report:

```sh
python3 tools/workbench.py obs doctor
python3 tools/workbench.py obs doctor --human
python3 -m unittest discover -s tests -p test_obs_doctor.py -v
```

The doctor checks executable presence and optional packages in the current
Python environment. It reads only the project `.codex/hooks.json`,
`.claude/settings.json` and `.claude/settings.local.json` files. It reports
recognized event names and exact Workbench hook commands, never the command
text or other configuration values. A registration is `configured` even if
it is disabled or not trusted; the effective trust and execution state
remain unknown. Malformed, oversized or symlinked files are not printed.

The report shows only allowlisted environment variable **names**. For the
three exporter selectors it reports a small set of recognized values;
unrecognized or multiple values are labelled `other_or_multiple`. No
endpoint, header, credential or arbitrary environment value is shown. It
does not inspect global, managed, plugin or inline Codex settings, check
local ports, identify a Langfuse plugin or query a backend. A missing file
or executable does not prove the feature is unavailable elsewhere.

Version detection is separate and opt-in:

```sh
python3 tools/workbench.py obs doctor --human --probe-versions
```

This runs detected executables with `--version` in a temporary working
directory and home, without inheriting credential or exporter variables.
Output is bounded and only a restricted version pattern is reported.
Unrecognized output, a timeout or a failed command is `unknown`. This is
not a network sandbox or a binary integrity check; only run version probes
for executables you trust. The normal doctor does not execute them.

The `documented` section refers to current [Codex hook](https://developers.openai.com/codex/hooks/),
[Codex OTEL](https://developers.openai.com/codex/config-reference/),
[Claude hook](https://code.claude.com/docs/en/hooks-guide) and
[Claude telemetry](https://code.claude.com/docs/en/monitoring-usage) documentation.
Installed versions and effective configuration can differ. The local JSON
and CSV exporter is implemented, but the doctor leaves local execution and
backend verification unknown until a separate test supplies that evidence.

## See a request cross a process boundary

Use a separate environment for the optional MCP tools. The first install
may need a package download. The demonstration itself uses local stdio.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install 'mcp==1.30.0' 'jsonschema==4.26.0'
.venv/bin/python tools/workbench.py obs mcp-demo
.venv/bin/python -m unittest discover -s tests -p 'test_obs*.py' -v
```

Predict the error count before running the demo. The [client](../../tools/obs_demo.py)
sends three requests to a separate [sample server](../../tools/obs_sample.py).
A second [read-only server](../../tools/obs_mcp.py) checks what survived.

| Synthetic request | Observed server result | Count |
|---|---|---:|
| Validate shipment quantity 4 | Accepted | 1 |
| Validate shipment quantity 0 | Validation error | 1 |
| Simulate unavailable route | Integration error | 1 |

The client supplies one trace ID and three distinct parent span IDs in
[`_meta.traceparent`](https://modelcontextprotocol.io/specification/2026-07-28/basic).
The server accepts the version 00 subset of [W3C Trace Context](https://www.w3.org/TR/trace-context/).
Missing or invalid context starts a separate trace with no parent. Stored
IDs are keyed pseudonyms. The client reopens the database and checks all
three links against the original inputs. This exercises explicit propagation
between the test client and server. Hook IDs do not automatically join these spans.

The health tool returns counts by source. For the two sample tools it
also reports errors by category and nearest-rank p50 and p95 handler
times. A fast operation may round down to zero milliseconds. These three
calls cannot estimate production latency. Transport time, requests rejected
by the SDK before the handler and calls to other servers are outside this
measurement. No SAP system receives an IDoc.

### Ask the read-only server for trace evidence

The same `obs mcp-demo` command also asks `list_traces` for a local trace
token, then calls `get_trace` through MCP stdio. Predict what the three
server spans will say about their parents: the client sent parent IDs, but
this particular demo did not store client spans. The returned `mcp_trace`
reports three `missing parent` relationships. The stored parent IDs are
evidence that context was supplied, not evidence that a parent record exists.

To use the server from an MCP client, start the stdio command
`.venv/bin/python tools/obs_mcp.py` with this checkout as the working
directory and register it in that client's project configuration. Call
`list_traces`, then pass one returned `trace` token to `get_trace`. The
structured tool schemas describe the fields. Each timeline row includes
a report-local span label, parent label when supported, source, tool,
status, duration and any known error or outcome. A missing, duplicate or
cyclic relationship stays visible instead of becoming an invented link.
The tools advertise a read-only hint; clients must still decide whether to
trust a server.

Only unexpired, validated sample MCP client and server spans are shown.
The server reads this checkout's SQLite store without pruning or exporting
it. Corrupt active rows, an invalid retention setting or a row whose index
disagrees with its payload return `unavailable`. A missing store or one
without traces returns `empty`. The list is limited to 100 traces, the
store scan to 5,000 active events and one detail to 256 spans; larger
results return `limit_exceeded` rather than a partial answer. A token may
also be `invalid_token`, `not_found` or `ambiguous`.

Trace tokens are derived from pseudonymous IDs and remain linkable within
the local store. Timestamps, tool names and outcomes can also reveal work
patterns, so share the result only with an authorized client. Raw IDs,
prompts, arguments and results are not returned. This experiment uses
synthetic data and local stdio; a remote client, access control and
production telemetry have not been tested.

### Compare two observed traces

Predict the difference between the two timeout scenarios below. Each has
two client attempts, including one timeout and one retry. In one scenario
the first server handler reports an integration error; in the other it
reports success. Run the fresh exercise:

```sh
.venv/bin/python tools/workbench.py obs trace-demo
```

The `comparison` section comes from the read-only MCP server's
`compare_runs` tool. It reports two observed server requests in each
trace: one server error before and none after. Client timeouts remain one
in each. Its deltas mean **after minus before**. It also gives the observed
server error rate and nearest-rank p50 and p95 handler durations. Those
durations are measured separately on each fresh run and can vary.

For your own authorized local review, obtain two tokens from `list_traces`
and pass them as `before` and `after` to `compare_runs`. Each token selects
one trace; it does not establish that a complete run was recorded. Client
attempts and server requests are separate views and are never added together.
A missing tool on one side has no error-rate or latency delta. A zero or
negative difference in *observed* counts does not prove that no activity
occurred. Duplicate span IDs or colliding trace tokens return `ambiguous`;
the same store and per-trace limits as `get_trace` apply.

The two examples deliberately fail at different points, so the difference
does not establish a performance regression or an improvement. The report
omits trace IDs and tokens, but counts and tool names still describe work
patterns. It uses only the synthetic, instrumented MCP sources, not all
agent activity, production traffic, business effects or remote backends.

## Did the timed-out tool already save the credit?

**WB-116 · Integration engineer and returns lead**

In two separate runs a caller asks a tool to save a return credit. Approval
is at minute zero. The credit is due by minute five. The first reply never
arrives. The server stops. The caller repeats the same request at minute
six. Predict the number of credits and the first saved minute in each run.
What information is missing from the caller's account?

**Offline lesson.** Open **MCP timeout** in the workshop or run
`python3 tools/workbench.py cycle` and open `.workbench/credits.html`.
Make a prediction before revealing the server spans. Check the ledger
before looking at the retry. The page uses a [saved summary](credit-run.json).
It works without the MCP package.

**Fresh run.** Use the optional environment described above.

```sh
.venv/bin/python tools/workbench.py obs credit-demo
.venv/bin/python -m unittest discover -s tests -p test_obs_credit.py -v
```

The [exercise](../../tools/obs_credit.py) sends one synthetic return
reference over local standard input and output. Each scenario uses a
separate ledger. A test filter drops the first tool result after the
handler finishes. The MCP client actually waits for its one-second read
timeout. The simulated ledger minutes are independent of that real wait.
The first server exits before we inspect the ledger. A fresh process
receives one retry using the same reference and fixed amount.

```mermaid
sequenceDiagram
    participant C as MCP client
    participant S as First server
    participant L as Credit ledger
    participant R as Restarted server
    C->>S: Attempt 1 with trace and parent span
    alt A · Simulated failure before save
        S--xC: Error reply dropped
    else B · Successful save
        S->>L: Commit at minute 3
        S--xC: Success reply dropped
    end
    Note over C: Read timeout
    Note over L: Reopen and count credits
    C->>R: Attempt 2 with same trace and new parent
    R->>L: Check the same return at minute 6
    R-->>C: Success
```

<details>
<summary>Check your prediction against the two runs</summary>

| Evidence | A · Error before save | B · Save before timeout |
|---|---|---|
| First client observation | Timeout | Timeout |
| First server observation | Integration error | Saved |
| Credits after first server exits | 0 | 1 |
| Retry at minute 6 | Saved | Recognised repeat |
| Final ledger | 1 credit at minute 6 | 1 credit at minute 3 |
| Five-minute rule | Late | On time |

Both callers eventually saw success. Only A needs a late-credit review.
The same [guarded ledger write](../return-deadline/lab.py) used in the
[returns lab](../return-deadline/README.md) keeps the original minute and
rejects a changed amount. This exercise fixes the amount at 800 synthetic
cents. No money moves.

</details>

### Read the trace without counting a request twice

For events in the local store, run `python3 tools/workbench.py obs traces`
and `python3 tools/workbench.py obs trace TOKEN`, replacing TOKEN with a
value from the listing. Tokens remain stable if other traces expire. A
deleted trace cannot be selected. A token is derived from the stored
pseudonym and remains linkable within that store. Treat it as private.
The second command shows a timeline and parent tree. Missing or duplicate
parents and cycles are labelled. A root
without a parent is a recorded root, not proof of a complete trace.
The disposable credit demo removes its store after the report, so it does
not populate this viewer. To run the experiment and view both trees from
the returned observations, use the optional MCP environment.

```sh
.venv/bin/python tools/workbench.py obs trace-demo
```

Each case shows its ledger outcomes alongside the timeline and tree.
The two root spans represent attempts. Each linked child is a server
observation. The timeline shows the server's `saved`, `repeat` or
`not_saved` outcome where recorded. The client outcome is unknown.
These values describe what the instrumented handler reported. The separate
ledger check is evidence of what was saved after the server stopped.
Remove a child from your sketch. Can you still tell whether
that server saved the credit? The tree labels are local to each report.
The command does not save the demo in the checkout's event store. Hook
observations are shown by `obs timeline`.

1. In `events`, group by `trace_id`. There are two traces. Each contains
   two client attempts and two server spans. The client records
   `retry_count` as 0 or 1.
2. Within one trace, match each server's `parent_span_id` to the client's
   `span_id`. The server may finish first. Sorting by arrival can give the
   wrong pairing. Missing or duplicate parents fail the exercise.
3. Compare `health.clients` with `health.sample_tools`. Four client
   attempts include two retries. Four server requests describe the same
   traffic. Only one handler failed, although two callers timed out.
   A server error here describes an integration failure before the write.
   A client timeout alone leaves the business effect unknown.
4. Check `cases` for the independently reopened ledger. The lab knows
   which temporary store belongs to each trace. A real system needs an
   authorised lookup using a stable operation key. A trace ID alone
   cannot replace that key.

The read-only summary counts client outcomes separately from handler
latency. It omits trace IDs, request arguments, amounts and replies.
The CLI also shows restricted events with local pseudonyms. The demo
discards both ledgers and its event store on exit. The browser replay
contains only counts, simulated minutes and fixed labels.

**Decision.** The integration engineer permits one retry for this
synthetic receiver because it checks the same return ID and amount.
If a provider offers a status lookup, use it first. Without duplicate
protection or a reliable lookup, hold the request for the returns lead
to reconcile. Reconsider the policy for split payments or a receiver
that forgets keys before the retry window ends. Test both sides of
the commit and check the original saved time before accepting a change.

**Limit.** We drop a completed reply. We did not test a handler still
running after timeout, cancellation, concurrent retries, a remote
transport or bank settlement. The [retry review](../../skills/retry-review/SKILL.md)
helps apply that distinction to a different operation.

### Verify the installed Codex client

With a local Codex CLI and the same environment, run the optional check.

```sh
.venv/bin/python labs/ai-observability/check_codex.py
```

The [probe](check_codex.py) creates a disposable home and project, supplies
only the two local stdio servers and queries the experimental
[Codex app server](https://developers.openai.com/codex/app-server/).
It opens an ephemeral thread and makes direct tool calls without starting
a model turn. It neither approves hooks nor edits your installed settings.

**Local observation with Codex CLI 0.179.0-alpha.5.1** — six project
hooks discovered, all untrusted. One synthetic validation went through
Codex, the parent and trace IDs matched and the health query returned
one request. The coverage tool returned one server span with an unobserved
parent: the probe did not record a client span. Hook execution by a trusted
interactive client remains unverified. The app-server protocol can change
between builds.

## Connect a project deliberately

The demos above are enough for the lesson. For a separate synthetic
project trial, review the [Codex example](codex-hooks.example.json)
and the [hook reference](https://developers.openai.com/codex/hooks/).
Merge only the entries you want into the trusted project's
`.codex/hooks.json`. Check for duplicate registrations, review each
command before granting trust and start from the checkout root with
`WORKBENCH_OBS_ENABLE=1 codex`. Omit the variable to disable recording.
No global hook configuration is needed. A registered hook can still
receive sensitive stdin, even if recording is disabled. Remove the
registration to stop that delivery.

For [Claude Code](https://code.claude.com/docs/en/hooks), an optional
project entry in `.claude/settings.local.json` can capture a Bash result.
Use the same opt-in variable when starting the client.

```json
{
  "hooks": {
    "PostToolUse": [{
      "matcher": "Bash",
      "hooks": [{"type": "command", "command": "python3 tools/obs_store.py"}]
    }]
  }
}
```

This single hook produces an incomplete observation. Add a matching
`PreToolUse` registration to observe a pair. A live Claude session has
not been tested. The [adapter](../../tools/obs_store.py) accepts at most
64 KiB of stdin. It checks both the process directory and the supplied
hook directory when present. It discards prompts, arguments, results,
paths, unknown tool names and raw IDs. It never reads transcripts.
Failures are silent so that telemetry cannot block the agent. Missing
telemetry cannot prove that an agent did nothing.

## Compare usage with a task result

Two proposed workflows run the same two fictional cases. A uses 1,000
input and 100 output tokens on each case. B uses 2,000 input and 200
output tokens on each case, including 500 cached input tokens. Predict
which is cheaper and whether the cheaper one completes more cases.

```sh
python3 tools/workbench.py obs cost-demo
python3 -m unittest discover -s tests -p test_obs_cost.py -v
```

The fixtures assign one success to A and two to B. The exercise uses
invented USD rates per million tokens. Input costs 2, cached input costs
0.5 and output costs 4. Estimated totals are 0.0048 for A and 0.0081 for
B. These are calculations from fixture values, not provider charges.
The input count includes cached input, so the formula charges the cached
part once at its own rate.

```text
estimate = ((input − cached) × input rate + cached × cached rate
            + output × output rate) / 1,000,000
```

No model, real task or evaluator ran. The `task_success` values are
fixture labels. No latency, quality score or business result was measured.
The calculator returns unknown if a required token count or price is
missing. Zero cached tokens must be observed or explicitly supplied.
It rejects cached counts larger than the input and non-finite prices.
Real billing needs a dated provider price, model and usage evidence,
currency, service-specific terms and a way to reconcile invoices. The
current agent adapters do not capture model tokens or provider costs.

The AI engineering lead should compare the same representative tasks and
agreed quality criteria before selecting a workflow. Revisit the decision
when the price, cache hit rate or success threshold changes. A lower
synthetic estimate alone cannot establish a production saving.

### Group synthetic usage

In [this fixture](cost-fixture.json), two complete calls cost 0.0024 USD
each under the fictional rates. A third call is missing its cached input.
Predict the known subtotal and the total before running the report.

```sh
python3 tools/workbench.py obs cost labs/ai-observability/cost-fixture.json
```

The known subtotal is 0.0048 USD. The total is `null` because one call
has unknown cost. The report groups by explicit task, session and model
labels. A null label is an unattributed group. An empty list has no total.
Each row represents one call, so duplicate rows are counted twice. The
caller owns deduplication. One fictional USD price card applies to all
rows, including rows with different model labels.

Now consider two calls whose costs are both known, but only one has a task
ID. Predict whether the total for task T1 is complete:

```sh
python3 tools/workbench.py obs cost labs/ai-observability/cost-unattributed.json
```

The overall estimate is 0.0048 fictional USD. T1 has a known subtotal of
0.0024, but its `estimated_total` is `null`: the unattributed call might
belong to T1. The null-label bucket describes the observed unassigned calls;
it is not a real task. Session S1 and model M1 remain complete for this
fixture because both calls identify them. This rule also applies to dated
and reconciled reports. It does not detect unobserved calls or prove that
the supplied labels are correct.

### Reconcile overlapping usage observations

The same model request may be observed by an SDK and a gateway. Predict
what happens if you add both measurements as separate calls. Then run:

```sh
python3 tools/workbench.py obs usage-reconcile labs/ai-observability/usage-overlap.json
python3 -m unittest discover -s tests -p test_obs_cost.py -v
```

The fixture assigns the same session and operation ID to two observations
of attempt 1. It assigns a different operation ID to retry attempt 2. The
report combines the first two records and counts the retry separately.
The two known estimates total 0.0048 fictional USD. Attempt 3 has conflicting
input counts, so its cost is unknown. A sixth observation has no operation ID
and could overlap with any existing attempt; it is unlinked. The complete
total and group totals are therefore unknown. The report shows which source
supplied each non-null field and which fields conflict. Missing measurements
can be filled by another observation only if the supplied values agree.

The operation ID must identify one attempt, be shared by both observers and
be unique within a session. Those properties are assumptions supplied by
the fixture; the tool cannot prove them. A retry must get a distinct ID.
Two records without the necessary IDs are not merged, and their unlinked
count is not added to the number of identified operations. Identical IDs
from different sessions remain separate. A conflict prevents estimating
that operation, and the report does not choose a preferred source.

Use synthetic data only: the input labels and source names are caller-supplied
and are included in the output. The tool does not collect SDK or gateway
events, check real identity mappings, compare invoices or prove production
costs. Unlike this explicit reconciliation exercise, `obs cost` still
treats every input row as a call.

For a model and date comparison, try the separate dated fixture.

```sh
python3 tools/workbench.py obs cost labs/ai-observability/cost-dated.json
```

For the guided version run `python3 tools/workbench.py cycle` and open
`.workbench/usage.html`. Choose each call and predict its price card.
Compare calls 1 and 2 at the date boundary. Then choose call 4 and
explain why a known subtotal does not make the total known. The page
uses the Python report generated during the last successful cycle.

Predict which M1 rate applies on February 1. Each fictional card has a
start date and an exclusive end date. The new rate applies on that date.
M3 has no matching card, so its cost and the overall total are unknown.
The known subtotal is 0.0102 USD. A missing date, model, price or token
count also leaves that call's cost unknown. Overlapping periods for one
model are rejected even if no call uses them. The output includes the
fictional price cards and the selected version for each call.

Real multi-model analysis needs verified provider pricing and billing rules.
These fixtures use dates, not time zones, and cannot represent a rate
change during a day. This command does not read the event store or capture
model usage. It accepts fictional USD prices and synthetic data only.

Copy the fixture to try other synthetic counts. Keep real identifiers and
customer data out of it. A zero cached count is different from `null`.
Use decimal strings for the fictional per-million rates. The report
preserves the input labels, so share it only when those labels are safe.

## Check a synthetic diagnosis

Two workflows respond to the same three fictional integration cases.
Each answer has a cause, severity and proposed action. Predict which
workflow has a complete set of correct answers. Does a completed tool
call prove that the diagnosis is correct?

```sh
python3 tools/workbench.py obs evaluate labs/ai-observability/evaluation-fixture.json
python3 -m unittest discover -s tests -p test_obs_eval.py -v
```

The [fixture](evaluation-fixture.json) supplies both expected labels and
candidate answers. The evaluator compares each field exactly. Workflow A
has one matching case, one with two wrong fields and one missing answer.
Workflow B matches all three. A's complete score is unknown because three
fields are missing. B matches all nine checks and scores 1. The report also counts
execution outcomes. A completed call can still have a wrong answer.

A mismatch makes a case fail. A case with missing fields and no mismatch
is unknown. Execution and diagnosis are separate observations. For example,
an error may coexist with a supplied answer, but it does not establish that
the workflow ran successfully. Missing workflow rows are unknown, and
repeated case IDs are rejected. Scores are the proportion of matching
fields only when every field is present, rounded to four decimal places.

The labels are invented for this exercise. No IDoc was sent, model called
or human consulted. Exact equality does not judge explanation quality,
security, user satisfaction or business results. Before using a similar
evaluation, have the integration owner review representative cases,
expected actions and error costs. Keep sensitive customer data out of
local fixtures. A revised expected answer needs a new fixture version.

### Generate a diagnosis with local rules

Run `python3 tools/workbench.py obs diagnosis-demo` to generate answers
from [synthetic inputs](diagnosis-inputs.json) and check them against the
separate evaluation fixture. Predict what an always-retry rule will do
for a missing segment and an invalid quantity. The rules workflow checks
the required fictional segment names first, then quantity and route. The
output records those steps and evaluates the generated diagnosis. The
always-retry baseline fails the first two cases and passes the route case.

The [tests](../../tests/test_obs_diagnosis.py) change one rule and observe
the evaluation fail. A message with no simulated problem returns no
diagnosis. This is a small deterministic program, not an AI agent or a
real IDoc validator. The segment names and decisions are invented. It
does not connect to SAP, collect telemetry from an agent or establish a
production rule. The step list is a local execution record, not an
OpenTelemetry trace.

### Trace the evaluated diagnosis

An integration owner asks whether the diagnostic process ran and whether
its answer matched the agreed case. Predict the task and evaluation results
before running this separate offline example:

```sh
python3 tools/workbench.py obs diagnosis-trace-demo
python3 -m unittest discover -s tests -p test_obs_diagnosis_trace.py -v
```

```mermaid
flowchart LR
  A[Read synthetic fixtures] --> B[Validate message]
  B --> C[Select rule]
  C --> D[Mock generation]
  D --> E[Evaluate against fixture]
  E --> F[(Reopen six local spans)]
```

The workflow reads case C2 and its independent expected label, executes the
validation and rule-selection functions, calls a deterministic mock provider
and evaluates its structured answer. One task span and five child spans are
written to a disposable SQLite database and reopened. The task finishes and
the fixture verdict is `pass`. The output lists the completed steps; stored
events contain generic types and metadata, not fixture input, tool output
or exception text. Mock-reported token counts are fictional.

The test also supplies a well-formed wrong answer: execution remains `ok`
while the evaluation verdict is `fail`. Malformed provider output marks the
model and task spans as errors. A failing event writer does not change the
diagnosis or verdict in the test. This is a single-process v1 synthetic
trace, not OTLP or a distributed trace. No actual SAP system, real model,
human review or business outcome was measured. Exact matching to one
fictional label does not establish a safe production diagnosis.

### Correlate an integration and a diagnostic step

A confirmation service commits a record but its caller does not receive the
reply. Predict whether a retry creates a second confirmation, and whether a
trace alone proves what a customer received. Install the optional SDK as in
[the OpenTelemetry exercise](#send-the-diagnostic-trace-to-a-local-receiver),
then run:

```sh
.venv-otel/bin/python tools/workbench.py obs integration-trace-demo
.venv-otel/bin/python -m unittest discover -s tests -p test_obs_integration_trace.py -v
```

```mermaid
sequenceDiagram
  participant O as Order process
  participant C as Confirmation process
  participant D as Disposable SQLite
  participant R as Loopback OTLP receiver
  O->>D: Commit order and outbox
  O->>C: First delivery + traceparent
  C->>D: Commit confirmation
  C--xO: Reply deliberately discarded
  O->>O: Mock diagnosis: check ledger
  O->>D: Query confirmation independently
  O->>C: Retry + traceparent
  C->>D: Same key: no second effect
  O->>D: Acknowledge outbox
  O-->>R: Order and diagnosis spans
  C-->>R: Confirmation spans
```

The order and confirmation operations reuse the [order lab](../order-confirmation/README.md)
in separate local processes. A W3C `traceparent` is passed to each child on
stdin. Both processes export OTLP/HTTP to a temporary receiver on loopback.
The receiver checks nine spans, their common trace ID, both cross-process
parent links and the absence of span attributes, events and links. The
exporter uses only the fixed loopback endpoint and does not inherit proxy or
exporter settings. The response is deliberately discarded after the first
subprocess completes; it is not a real network timeout.

The deterministic mock recommends `check_ledger` because the reply is
missing. A separate read-only query observes one confirmation before retry.
The retry returns `created_confirmation: false`; the final stores contain
one order, one confirmation and no pending outbox event. The test also checks
that malformed context fails the experiment. A saved confirmation is not
proof that a customer received a message.

Now predict whether the business work still finishes if the receiver rejects
telemetry. The same command runs a second isolated workflow in which the
loopback receiver returns HTTP 400 for every export. In the local test it
rejected nine requests and accepted zero spans. The first ledger count, retry
result, final counts and mock diagnosis matched the accepted run. With no
accepted spans, the report leaves cross-process parent verification unknown.
This demonstrates fail-open behavior for this specific synchronous exporter
rejection; it does not prove delivery, later recovery, or behavior under every
timeout, process crash or storage failure.

This is a local OTLP receiver, not a Collector or backend query. The subprocess
is not a message broker, and the diagnosis is a fixed function, not a model
call. No SAP system, remote service, production recovery or customer outcome
was tested. Check actual transport, access controls, idempotency and business
state before applying the decision to a real integration.

## Did the skill run?

An agent read a skill file. Can that prove it invoked the skill or that
the task succeeded? Predict the counts before running the isolated example.

```sh
python3 tools/workbench.py obs skill-demo
python3 -m unittest discover -s tests -p test_obs_skills.py -v
```

The runner discovers two fixed descriptors, [version 1](skill-demo/v1/SKILL.md)
and [version 2](skill-demo/v2/SKILL.md). Their Python implementations are
explicitly mapped in the [runner](../../tools/obs_skills.py). Version 1
always recommends a route retry. Version 2 uses the synthetic diagnostic
rules. These descriptors are lesson fixtures. They are not registered
Workbench skills or evidence of an agent interpreting the text.

The runner emits two discovery events, then explicitly calls version 1
once and version 2 twice. One version 2 invocation receives an invalid
synthetic input and fails. The other calls complete. Each invocation has
a separate pseudonymous key. A terminal event includes a measured local
duration. The runner reopens its temporary SQLite store before reporting.
It removes that store on exit and does not change the checkout's events.

| Version | Discovered | Invoked | Completed | Failed |
|---|---:|---:|---:|---:|
| 1 | 1 | 1 | 1 | 0 |
| 2 | 1 | 2 | 1 | 1 |

The independent C2 fixture evaluates the completed outputs. Version 1
fails the diagnosis checks. Version 2 passes them. A completed function
therefore does not prove the business decision is correct. Incomplete
start or terminal records remain incomplete. Duplicate or conflicting
records are marked ambiguous and do not add a completion. Durations are
reported only for paired terminal records.

The `skill-demo` event source is synthetic and accepts only this named
skill and its two versions. Its discovery and explicit invocation fields
are emitted by the example runner. Existing Codex and Claude hooks do not
gain skill attribution from a file read. The local example does not test
an interactive agent, user outcome, model tokens or cost. A failed local
telemetry write is ignored by the example invocation. The demo reports
an error if its own evidence is incomplete. It does not attribute other
tools or general project skills to these invocations.

`python3 tools/workbench.py obs skills` summarizes only `skill-demo`
events in the checkout store and applies its normal retention policy.
An empty result means no such synthetic events are stored. The isolated
demo does not populate that store. Hook reads are excluded.

## Trace the diagnostic workflow

### Send the diagnostic trace to a local receiver

Predict what the diagnostic result will be if the telemetry receiver
rejects the export. Then install the optional Python packages in a
separate environment and run the experiment.

```sh
python3 -m venv .venv-otel
.venv-otel/bin/python -m pip install 'opentelemetry-sdk==1.46.2' 'opentelemetry-exporter-otlp-proto-http==1.46.2'
.venv-otel/bin/python tools/workbench.py obs otel-demo
.venv-otel/bin/python -m unittest discover -s tests -p test_obs_otel.py -v
```

The SDK creates a workflow span and three child spans around validation,
rule selection and diagnosis. Its OTLP/HTTP exporter sends protobuf to
a temporary receiver bound to `127.0.0.1`. The receiver checks four
spans, parent and trace IDs, the fixed service name, and the absence of
span attributes, events and links. The report uses names in place of raw
IDs. An isolated worker starts without inherited environment variables,
and its HTTP client does not use the host's proxy settings.

The experiment then repeats with a receiver that returns HTTP 400 for
each export. The diagnosis stays `invalid_quantity` with the correction
action. Four rejected requests and zero accepted spans are reported.
This shows the selected synchronous export failure did not change this
local operation. It does not prove behaviour for every exporter failure.

The receiver is a test server, not an OpenTelemetry Collector. No backend,
remote endpoint, model or SAP system was tested. The
[OpenTelemetry Python exporter guide](https://opentelemetry.io/docs/languages/python/exporters/)
describes the SDK exporter used here. Review the actual Collector, network
access, authentication and data policy before considering an external
export. The default Workbench commands do not enable this experiment.

### Forward through a local Collector

Predict what happens if the Collector stops after the first trace. Will
the next diagnostic operation still return its result? On an Apple silicon
Mac, use the optional SDK environment from the previous section and install
the official Collector binary in the ignored `.workbench` directory.

```sh
mkdir -p .workbench/otelcol
curl --fail --location --silent --show-error https://github.com/open-telemetry/opentelemetry-collector-releases/releases/download/v0.167.0/otelcol_0.167.0_darwin_arm64.tar.gz -o .workbench/otelcol/otelcol.tar.gz
tar -xzf .workbench/otelcol/otelcol.tar.gz -C .workbench/otelcol otelcol
.venv-otel/bin/python tools/workbench.py obs collector-demo .workbench/otelcol/otelcol
```

On another platform use the matching binary from the
[official Collector installation guide](https://opentelemetry.io/docs/collector/install/).
This run was observed locally with Collector 0.167.0 on macOS arm64 and
Python 3.11. The test suite can use an existing binary when its path is
set in `WORKBENCH_OTELCOL`.

```sh
WORKBENCH_OTELCOL="$PWD/.workbench/otelcol/otelcol" .venv-otel/bin/python -m unittest discover -s tests -p test_obs_collector.py -v
```

The command starts a disposable Collector with an OTLP/HTTP receiver and
exporter bound to loopback. The SDK sends four spans. A separate local
verification server receives and checks them after the Collector forwards
them. It checks the service name, parent links and absence of span
attributes, events and links. Then the Collector stops. The same diagnostic
still returns `invalid_quantity`, and the verifier sees no new spans.
The report contains span names and counts, not payloads or trace IDs.

The worker and Collector do not inherit exporter headers or proxy settings.
Their configuration and process are removed after the experiment. This
does not test a production Collector configuration, persistent queue,
remote backend, recovery after network interruption or real agent data.
The SDK export is synchronous here. A real application must also assess its
own timeout and throughput requirements.

### Recover after a receiver outage

Keep the Collector binary and optional SDK environment from the previous
exercise. Predict how many spans reach the verifier if it returns HTTP 503
until the diagnostic finishes, then becomes available.

```sh
.venv-otel/bin/python tools/workbench.py obs collector-recovery .workbench/otelcol/otelcol
WORKBENCH_OTELCOL="$PWD/.workbench/otelcol/otelcol" .venv-otel/bin/python -m unittest discover -s tests -p test_obs_collector.py -v
```

The command runs two separate Collectors and a temporary local receiver.
In both runs, the receiver rejects requests until the diagnostic operation
finishes. The Collector stays running. With its queue and retry disabled,
the verifier received zero spans after recovery in the local run. With a
bounded in-memory queue and retries, it received four distinct spans with
the expected parent links. Both diagnostic results were identical. The
test checks that at least one downstream request was rejected in each run.

The SDK can also retry HTTP 503 responses. The disabled Collector run saw
more than four rejected requests locally, so count spans separately from
requests. Rejection counts and retry timing can vary. The recovery check
waits at most five seconds for queued delivery and briefly observes for
immediate duplicates. It cannot prove exactly-once delivery. See the
[Collector resiliency guidance](https://opentelemetry.io/docs/collector/resiliency/)
for queue and retry configuration.

The queue is in memory. This exercise does not restart the Collector,
fill the queue, exhaust the retry window or test persistent storage. It
uses synthetic spans and a loopback test receiver, not a remote backend.
For an operational decision, measure outage duration, queue capacity,
duplicates and recovery after process or host failure in the actual setup.

### Restart with a file-backed queue

The previous outage ends while the Collector is running. Predict what
survives if the Collector process is killed before the receiver recovers.
The file-storage extension is in the Contrib distribution. On Apple silicon,
install it in the ignored workshop directory and run the comparison.

```sh
mkdir -p .workbench/otelcol-contrib
curl --fail --location --silent --show-error https://github.com/open-telemetry/opentelemetry-collector-releases/releases/download/v0.167.0/otelcol-contrib_0.167.0_darwin_arm64.tar.gz -o .workbench/otelcol-contrib/collector.tar.gz
tar -xzf .workbench/otelcol-contrib/collector.tar.gz -C .workbench/otelcol-contrib otelcol-contrib
.venv-otel/bin/python tools/workbench.py obs collector-restart .workbench/otelcol-contrib/otelcol-contrib
```

The SDK creates four spans while the receiver returns HTTP 503. Each SDK
export receives a successful response from the Collector. The experiment
kills the Collector process, opens the receiver and starts a replacement
with the same configuration. It compares the received IDs and parent
links against the SDK's original in-memory spans. The IDs are not printed.

| Local run on macOS arm64 with Contrib 0.167.0 | Acknowledged by Collector | Recovered after restart |
|---|---:|---:|
| In-memory queue | 4 | 0 |
| File-backed queue with `fsync` | 4 | 4 |

Both runs use temporary storage and synthetic data. The test waits up to
seven seconds for file-backed delivery and checks briefly for duplicates.
It kills the process after the exports are acknowledged and at least one
downstream request has failed. Acknowledgement alone does not prove backend
delivery. This result does not prove exactly-once delivery, survival at
every crash point, disk or host failure, recovery after a full queue, or
provider backend ingestion. File storage contains telemetry while the
experiment runs. Temporary files are removed at exit, but filesystem
deletion does not guarantee erased bytes.

Use the optional test with a matching Contrib binary on other platforms.
The [file-storage extension documentation](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/storage/filestorage)
describes its configuration and recovery limits.

```sh
WORKBENCH_OTELCOL_CONTRIB="$PWD/.workbench/otelcol-contrib/otelcol-contrib" .venv-otel/bin/python -m unittest discover -s tests -p test_obs_collector_restart.py -v
```

### Verify ingestion in a local backend

A Collector can accept a trace while the backend is unavailable. What
evidence would show that the backend actually stored it? This experiment
starts Jaeger with in-memory storage and queries the returned trace. On
Apple silicon, use the Collector and SDK from the previous exercises and
install the [official Jaeger release](https://github.com/jaegertracing/jaeger/releases/tag/v2.23.0).

```sh
mkdir -p .workbench/jaeger
curl --fail --location --silent --show-error https://github.com/jaegertracing/jaeger/releases/download/v2.23.0/jaeger-2.23.0-darwin-arm64.tar.gz -o .workbench/jaeger/jaeger.tar.gz
tar -xzf .workbench/jaeger/jaeger.tar.gz -C .workbench/jaeger jaeger-2.23.0-darwin-arm64/jaeger
.venv-otel/bin/python tools/workbench.py obs jaeger-demo .workbench/otelcol/otelcol --jaeger .workbench/jaeger/jaeger-2.23.0-darwin-arm64/jaeger
```

The SDK sends four spans through a temporary loopback Collector to Jaeger.
The experiment queries Jaeger's v3 HTTP API by the SDK's trace ID and
checks all four returned IDs, names and parent links against the SDK's
in-memory spans. It also checks the fixed service name and the absence of
span attributes, events and links. IDs stay inside the isolated worker.
The local run used Jaeger 2.23.0 and Collector 0.167.0 on macOS arm64.

The experiment then stops Jaeger. The query becomes unavailable and at
least one subsequent SDK export reports failure. The diagnostic still
returns the same result. This test uses synchronous forwarding without a
Collector queue. It does not establish delivery after the backend returns.

```sh
WORKBENCH_OTELCOL="$PWD/.workbench/otelcol/otelcol" WORKBENCH_JAEGER="$PWD/.workbench/jaeger/jaeger-2.23.0-darwin-arm64/jaeger" .venv-otel/bin/python -m unittest discover -s tests -p test_obs_jaeger.py -v
```

Both services bind only to loopback and are stopped after the test. Jaeger's
memory store is discarded. This verifies only the temporary synthetic trace,
not a remote service, persistent storage, production access controls or
real agent telemetry. It does not change the read-only MCP health tool's
`backend_verified` field. See the [Jaeger query API documentation](https://www.jaegertracing.io/docs/2.23/architecture/apis/).

The local Jaeger process disables its own query self-tracing with
`OTEL_TRACES_SAMPLER=always_off`, as described in the [Jaeger monitoring
guide](https://www.jaegertracing.io/docs/2.23/operations/monitoring/).
Its exporter endpoint is also directed to a dedicated loopback probe. The
experiment fails if that probe sees a connection, including during shutdown.
An earlier version of the test left Jaeger's self-tracing at its default.
During investigation it attempted `localhost:4317` and the connection was
refused. If a local receiver was listening during an earlier run, it could
have received Jaeger's self-telemetry. Those runs used synthetic traces.

### Verify local evidence against a backend trace

The local event store and Jaeger exercises above can pass independently.
Do they describe the same call? Install `mcp==1.30.0` in the optional
OpenTelemetry environment, then use the same local Collector and Jaeger
binaries. Predict which records should exist before running:

```sh
.venv-otel/bin/python -m pip install 'mcp==1.30.0'
.venv-otel/bin/python tools/workbench.py obs verify-export .workbench/otelcol/otelcol --jaeger .workbench/jaeger/jaeger-2.23.0-darwin-arm64/jaeger
```

An instrumented client sends one synthetic validation request over MCP
stdio to a separate sample server. The server records one restricted event
in a disposable SQLite store and exits. The verifier reopens the store,
validates the event and checks its pseudonymous trace and parent IDs against
the client's SDK span. It then exports that client span through the
loopback Collector and queries Jaeger for the original trace and span IDs.
The local server event and the backend client span are **different related
observations**; the event itself is not exported to Jaeger.

On the local run, the tool returned its expected result, one valid event
was reopened, the Collector acknowledged one client span and Jaeger
returned that span with matching IDs. The report prints counts and states,
not IDs. A second call deliberately adds an invalid expired event to a
separate temporary store after the tool succeeds. Privacy validation
rejects that snapshot; the verifier's guard makes zero exporter calls and
no span appears in Jaeger during the short query check. The tool result
still succeeds. This tests that guard, not every possible exporter or agent.

All processes and data are local and temporary. This is a synthetic client
and sample MCP server, not a Codex or Claude session. It does not verify
remote delivery, a production privacy policy, every failure mode or business
effects. A Collector acknowledgement alone remains weaker evidence than
the matching backend query.

### Follow queued spans into a recovered backend

Predict whether an SDK acknowledgement proves that Jaeger has stored a
span. Run this experiment with the same local binaries and SDK:

```sh
.venv-otel/bin/python tools/workbench.py obs jaeger-recovery .workbench/otelcol/otelcol --jaeger .workbench/jaeger/jaeger-2.23.0-darwin-arm64/jaeger
```

The Collector starts while Jaeger is absent. A temporary loopback gate
returns HTTP 503 to its exporter; the Collector uses an in-memory queue
and retries. The SDK acknowledges four spans before Jaeger starts. After
the gate observes a rejection, the experiment starts Jaeger and lets
the gate forward the retried requests. It checks the forwarded span IDs
and queries Jaeger's v3 API for the original trace and parent links.

On the local macOS run, the SDK acknowledged four spans, the gate observed
at least one rejection, and Jaeger returned all four original spans. No
duplicate was observed during the short check. This shows that an SDK
acknowledgement can precede backend storage; it does not prove exactly-once
delivery. The gate accepts only the restricted synthetic span format and
does not forward ambient proxy or authentication settings.

The Collector and Jaeger remain on one machine and use memory storage.
The test does not cover a Collector restart, queue exhaustion, a long
outage, a remote backend, or production configuration. Compare this with
the separate Collector restart experiment above and the [Collector
resiliency guidance](https://opentelemetry.io/docs/collector/resiliency/).

### Compare backend storage after restart

Use the same local binaries and optional SDK environment. Predict whether
the trace is available after a clean Jaeger restart with memory storage and
with a file-backed Badger directory.

```sh
.venv-otel/bin/python tools/workbench.py obs jaeger-restart .workbench/otelcol/otelcol --jaeger .workbench/jaeger/jaeger-2.23.0-darwin-arm64/jaeger
```

Each run first queries four synthetic spans through the local Collector.
The Collector and Jaeger then stop. Jaeger must exit successfully before
it is restarted with the same storage. The memory run returns no spans.
The Badger run returns all four, with IDs and parent links checked against
the original SDK spans. A separate fresh Badger directory returns none.

The test uses temporary directories and removes them after the run. Disk
files can contain synthetic trace data while the test runs. Filesystem
deletion does not guarantee erased bytes. This is one clean restart on a
single machine. It does not test a crash, disk loss, retention expiry,
concurrency or a remote production backend. Badger's [official guide](https://www.jaegertracing.io/docs/2.23/storage/badger/)
describes its single-node limitation.

## Inspect the store and set retention

Run `python3 tools/workbench.py obs privacy-check` to inspect stored rows
against the restricted runtime schema and check that each indexed ID and
timestamp agrees with its payload. The command opens one read-only database
snapshot, includes expired rows and prints counts without payloads.
An absent or empty store reports `empty`. Invalid records report `invalid`
and exit 1. An unreadable or symlinked store reports `unavailable` and
also exits 1. A clean check exits 0.

Try predicting what happens when an old row contains an unapproved field or
its indexed timestamp disagrees with the event. Both rows are invalid, even
if a retention filter would hide them from an ordinary query.
The [test](../../tests/test_obs_privacy.py) inserts a synthetic secret in
an expired row. The check counts it without printing it or deleting it.
It checks at most 5,000 rows and rejects payloads over 32,768 bytes; a larger
store reports `unavailable` rather than a partial success. Export uses the
same row validation and also checks the retention configuration, so a valid
privacy result alone is not proof that export is available.
The schema check cannot prove that allowed identifiers are anonymous,
that SQLite deleted bytes are gone, or that another process has no access.
It checks the current store, not remote exports or later writes.

### Export a validated local snapshot

The project owner decides where an export may be kept and who may read it.
First run the synthetic tests. Predict what happens if a valid current event
and an expired event containing an unapproved field are in the same store.

```sh
python3 -m unittest discover -s tests -p test_obs_export.py -v
```

The test creates a disposable SQLite database. It confirms that the invalid
expired row blocks both formats without printing any event or the inserted
synthetic secret. A valid expired row is omitted from the result.

To inspect your own checkout's authorized local metadata, run one of these
commands from the project root:

```sh
python3 tools/workbench.py obs export --format json
python3 tools/workbench.py obs export --format csv
```

Both commands write to standard output; JSON is the default if `--format`
is omitted. The command opens the fixed checkout store read-only and checks
all rows in one SQLite snapshot, including expired rows, before producing
any output. It validates the event schema and checks that each row's indexed
ID and timestamp agree with its payload. Only events inside the configured
retention window are exported. An empty or absent store yields an empty
JSON event list or a CSV header. CSV uses an empty cell for `null`.

Invalid payloads, inconsistent indexes, a bad retention policy, a symlinked
store, an unreadable database or more than 5,000 stored rows fail with a
generic error and no event output. The check describes the snapshot at the
time of the read; it does not validate future writes. The command does not
prune the store or send data over the network.

Exports contain timestamps and pseudonymous identifiers. They can be
linkable and are not anonymous. Terminal history, redirected files and
their backups may outlive the store's retention window. Choose an approved
destination and retention policy before saving or sharing them. Schema
validation cannot guarantee that other local processes cannot access data,
and this local read is not a security boundary against a malicious user on
the same machine. No remote exporter or backend is verified by this command.

```sh
python3 tools/workbench.py obs timeline
python3 tools/workbench.py obs events
python3 tools/workbench.py obs prune
python3 tools/workbench.py obs prune --every-seconds 3600
```

The timeline assigns short labels for this report only. A repeated start,
multiple results or conflicting tool or turn metadata makes a group
ambiguous. Missing session or call IDs leave events unlinked. The event
view includes local pseudonyms. Keep this output private.

Reads and writes delete records older than **30 days** by default. Already
expired inserts are skipped. Set `WORKBENCH_OBS_RETENTION_DAYS` to an integer
from 1 to 3650 **consistently in all processes**. A shorter policy can
delete history before another process sees it. The last command checks
immediately and every hour until stopped with Ctrl+C. Without that process
or a scheduled one-shot prune, idle stores wait until the next access.
The read-only MCP tool hides expired rows without deleting them. Tests
cover an exact cutoff with an offset, a second cleanup and an idle sweep.

Predict what should happen if one row has an unparseable timestamp and
another is clearly expired. The retention tests show that cleanup refuses the
batch and preserves both rows. It validates every expiry candidate's payload,
ID and timestamp while holding the SQLite write lock; a malformed or
inconsistent candidate causes a generic error rather than a guessed deletion.
Run `obs privacy-check` to inspect the store without printing payloads, then
have the data owner decide how to handle invalid records. Until the issue is
resolved, cleanup stops and old data can remain beyond the intended retention
period. Hook telemetry writes also stop, but their errors do not block the
underlying agent. The check does not guarantee recovery from disk corruption,
secure erasure or timely cleanup while the store is unavailable.

The checkout owns `.workbench/observability/events.sqlite3`. Its directory
and database use private permissions on POSIX. The database contains the
key that makes IDs linkable. Deleting the store resets that key. SQLite
can retain deleted bytes. A process running as the same user can still
read the file. This is unsuitable for a shared compliance log. A malformed
retention policy stops writes and makes the health query unavailable.

## Decision record · Keep evidence local

The project owner sets the retention window. The operator decides whether
an incomplete call needs investigation. Use the [v2 schema](event-v2.schema.json)
for a restricted metadata record. Hook observations carry the source
and session. Codex turn IDs populate `task_id` when available. The call
key includes the source-scoped session. Older tool keys computed without
the session cannot be migrated from pseudonyms. A call spanning that
upgrade can appear incomplete. Only the three named sample MCP tools are
identified. A skill read supplies no proof of execution. Model tokens,
cost and successful business outcomes remain unknown.

| Option | Decision and reason to revisit |
|---|---|
| No collection | Appropriate if even linkable metadata is out of scope. |
| JSONL or SQLite | SQLite supplies transactions and a unique event ID. Different IDs can still describe the same work. Review contention before scaling beyond a local exercise. |
| [Langfuse Codex plugin](https://langfuse.com/integrations/developer-tools/codex) | Its transcript collection exceeds the exercise's metadata boundary. Revisit only after a separate privacy and export decision. |
| [OpenTelemetry](https://opentelemetry.io/docs/) | Consider when multiple services need a shared trace. A synthetic local Jaeger query was verified. Remote ingestion and production recovery remain unverified. |

**Teach it back.** The operator sees one hook pair and one recorded server
request in the same second. Did the agent call that server exactly once?
Explain what identifier you would need and what the server count measures.
Try the question with [the guide skill](../../skills/workbench-guide/SKILL.md).

<details>
<summary>One defensible answer</summary>

The server counted one instrumented request. A matching time alone cannot
link it to the agent. Ask for a shared trace and a verified parent span
before drawing that connection. Check coverage before claiming there were
no other requests.

</details>
