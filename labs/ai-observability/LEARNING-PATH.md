# Learn AI observability by following one decision

**Question:** a tool result is missing. Can the operator safely retry?
The workbench owner chooses the collection policy; the service owner decides
whether a business action can be repeated. Start with synthetic evidence and
explain what each observer actually knows.

Run the commands below from the repository root with Python 3.11 or newer.
They use fictional input and disposable stores; they do not call a model,
require API keys or enable remote telemetry. Their full output is JSON.
Make a prediction before each command, then compare it with your result.

```mermaid
flowchart LR
  A[Task and tools] --> B[Events and spans]
  B --> C[Local store]
  C --> D[Correlation and coverage]
  D --> E[Cost and quality]
  E --> F[Decision and next check]
```

## 1. Observe work without inventing facts

**Problem.** An operator wants to see which parts of an agent workflow ran.
An event records an occurrence. A span describes an operation with a start,
duration and optional parent. A trace links related spans. A metric aggregates
measurements; a log records an observation and its context. They answer
different questions and none alone proves that a customer received a result.

**Predict:** how many spans will two local functions and one mock model call
produce under one task? Can a rejected telemetry write stop the diagnosis?

```sh
python3 tools/workbench.py obs demo
```

**Check:** four spans reopen from SQLite. The tool and model spans name the
task span as parent. An identical event replay is ignored, while a changed
payload with the same ID is rejected. The injected writer failure counts four
failed writes and the diagnosis remains unchanged. The 120 input and 24
output tokens are fictional values reported by the mock; they are not a
measurement from a tokenizer or an invoice. A timeout is injected immediately,
without a network call. Failed-attempt usage is unknown, so the retry total
is unknown. See [the event exercise](README.md#try-this-first).

**Architecture decision:** decide which fields are needed before collecting
anything. Keep prompts and tool payloads out unless a separate, approved need
requires them. These synthetic spans do not describe a real agent.

## 2. Join observations only when identity supports the join

**Problem.** Different sessions can reuse a tool call ID. Hook reports are
observations at particular lifecycle points; they are not automatically a
complete span or a successful business action.

**Predict:** two sessions start `call1`. One result has session A; the other
has no session. How many calls can be paired safely?

```sh
python3 tools/workbench.py obs hook-demo
```

**Check:** `calls` reports one paired call, one incomplete call and one
unlinked event. The matching result shares the session and call identity.
Do not attach the unlinked event by time or tool name. A pair proves matching
observations, not that the receiver saved a business change. Hooks and native
SDK instrumentation observe different boundaries; neither should be assumed
complete. See [the hook exercise](README.md#try-this-first) and the
[review skill](../../skills/observability-review/SKILL.md).

**Architecture decision:** agree on a stable, scoped correlation key and
retain an unknown state for missing or conflicting IDs. Ask the receiving
system's owner to check the business record before a retry.

## 3. Distinguish an interrupted trace from a failed task

**Problem.** A process can stop before its open spans are written. Seeing
only a child record does not establish the outcome of the parent task.

**Predict:** what remains after the worker commits one tool span and is
killed before the task closes?

```sh
python3 tools/workbench.py obs interruption-demo
```

**Check:** the completed comparison has four spans; the interrupted store
has one tool span and one missing parent. `task_outcome` is `unknown`.
The test deliberately kills a local synthetic process at one point; it does
not establish behavior after power loss or an external service outage. See
[the interruption exercise](README.md#interrupt-a-task-after-a-tool-finishes).

**Architecture decision:** before retrying a real write, inspect the
receiver by a business key and confirm its idempotency contract. Missing
telemetry alone is insufficient evidence for either success or failure.

## 4. Measure skill execution rather than file access

**Problem.** Reading a skill descriptor can mean discovery, selection or
another file operation. It does not prove the skill ran successfully.

**Predict:** will every discovered version have a successful invocation?

```sh
python3 tools/workbench.py obs skill-demo
```

**Check:** both versions are discovered. Version 1 has one completion;
version 2 has one completion and one failure. Separate fixture checks show
that completing code and producing the expected diagnosis are different
facts. This runner explicitly instruments a fixed synthetic skill; it does
not detect general Codex or Claude skill invocation. See
[the skill exercise](README.md#did-the-skill-run).

**Architecture decision:** preserve the source of attribution and each
lifecycle stage. Label inferred usage separately; never turn a file read
into a completion.

## 5. Compare price and quality with honest denominators

**Problem.** A cheaper run may produce fewer successful outcomes. Gateway
and SDK reports can describe the same model request, so adding them can
also double-count usage.

**Predict:** which fictional workflow costs less, and which completes both
synthetic tasks? Can every observed request in the reconciliation be priced?

```sh
python3 tools/workbench.py obs cost-demo
python3 tools/workbench.py obs usage-reconcile labs/ai-observability/usage-overlap.json
python3 tools/workbench.py obs diagnosis-demo
```

**Check:** in the cost fixture, A costs 0.0048 fictional USD and succeeds
once; B costs 0.0081 and succeeds twice. The reconciliation has two known
operations, one conflicting operation and one unlinked observation. The
known subtotal is 0.0048 fictional USD; the overall total is unknown. The
diagnosis demo compares three rule-generated answers with fixture labels:
the rules match nine checks, while the baseline mismatches six. These are
separate fixtures, not a combined cost-per-success measurement. No real
provider, invoice, SAP system or human quality review was measured. See
[cost](README.md#compare-usage-with-a-task-result),
[reconciliation](README.md#reconcile-overlapping-usage-observations) and
[diagnosis](README.md#check-a-synthetic-diagnosis).

**Architecture decision:** define the unit, time period, price source and
success criteria before comparing workflows. Keep execution, answer quality
and business correctness separate; missing usage cannot be priced as zero.
Use the [AI factory metrics guide](AI-FACTORY-METRICS.md) to define the
population and denominator before reporting a KPI.

## 6. Move from a local exercise to an integration check

The offline exercises cannot verify an exporter or backend. For a deeper
test, follow [the MCP exercise](README.md#see-a-request-cross-a-process-boundary)
and [the OpenTelemetry exercise](README.md#send-the-diagnostic-trace-to-a-local-receiver).
They require the optional dependencies stated in those sections. The local
receiver accepts synthetic spans; it is not a production backend. The
[local Jaeger exercise](README.md#verify-ingestion-in-a-local-backend) adds a
backend query, with separate binary requirements. Check the version and
scope of each result before applying it elsewhere.
Use [technology choices](TECHNOLOGY-CHOICES.md) to compare the different jobs
of instrumentation, gateways and backends before introducing another service.

**Practice handoff:** draw the last verified boundary, list one unknown and
one alternative explanation, name the owner of the next check, and state the
condition that would make a retry safe. Use the
[observability review skill](../../skills/observability-review/SKILL.md) to
challenge the handoff. A learner trial and any real deployment remain unverified.
