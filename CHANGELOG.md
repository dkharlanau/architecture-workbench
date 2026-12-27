# Changelog

## Unreleased

- Completed WB-162 in the [decision inventory](decision-playbooks/decision-inventory.md).
  Paste a question, follow-up or skill name to find its case. If an area
  filter hides the match, widen the search without retyping. In 18 cases
  with evidence, the right case came first for all 18 titles and all 18
  follow-up questions, up from 13 and 4 respectively. These are synthetic
  checks. No learner trial measured how fast the search feels. All 278
  tests passed with optional tools. Offline Chrome, Firefox and WebKit
  checks covered the new search at 320, 375 and 1280 pixels.

- Completed WB-161 with the [decision inventory](decision-playbooks/decision-inventory.md).
  Search a symptom, predict a result and choose a proposal with its own
  acceptance check. The 19 cases cover 14 labs and 14 suggested skills.
  The returns scan missed a five-minute promise and met a ten-minute
  promise with the same saved credits. All 276 checks passed with optional
  dependencies. Offline Chrome, Firefox and WebKit checks covered the
  routes and Markdown drafts at 320, 375 and 1280 pixels. WB-115 remains
  a plan. Learner outcomes and production behaviour remain unverified.

- Completed WB-160 with an [observability maturity exercise](labs/ai-observability/MATURITY.md).
  A synthetic-only assessment reports declared checks, gaps and unknowns with
  evidence requirements, without assigning a score or claiming verification.
  Tests cover missing, conflicting, malformed and oversized input. Real
  organizational assessment and human review remain outside the exercise.

- Completed WB-159 in the [cross-process observability exercise](labs/ai-observability/README.md#correlate-an-integration-and-a-diagnostic-step).
  A second synthetic run rejects all nine telemetry requests while preserving
  the same checked business counts, retry result and mock diagnosis. Tests
  verify zero accepted spans and unknown trace links. Other failure modes and
  recovery remain unverified.

- Completed WB-158 in the [observability lab](labs/ai-observability/README.md#correlate-an-integration-and-a-diagnostic-step).
  A synthetic order workflow propagates trace context to separate confirmation
  processes, checks the ledger after a deliberately discarded reply, and
  verifies an idempotent retry. Loopback OTLP and malformed-context tests ran;
  real brokers, models, backend ingestion and customer outcomes remain unverified.

- Completed WB-157 in the [observability lab](labs/ai-observability/README.md#trace-the-evaluated-diagnosis).
  A synthetic workflow traces fixture reading, validation, rule selection,
  mock generation and evaluation in one disposable local trace. Tests cover
  reopened spans, an incorrect diagnosis, malformed output and failed writes.
  Real SAP, model, distributed tracing and human review remain unverified.

- Completed WB-156 with [AI factory metrics](labs/ai-observability/AI-FACTORY-METRICS.md).
  The guide defines proposed adoption, reliability, efficiency, quality,
  coverage and business-value measures. A synthetic CLI exercise reports
  bounds for unknown task outcomes; tests cover empty and invalid counts and
  every resolution in a small cohort. No human baseline was measured.

- Completed WB-155 with [agent integrations](labs/ai-observability/AGENT-INTEGRATIONS.md).
  The offline inspector compares six public coding-agent integrations and
  separates documented mechanisms from local evidence. Tests cover agent
  selection and offline use. A fresh disposable Codex app-server probe found
  six untrusted hooks and linked one synthetic MCP request; a model turn,
  trusted interactive hook execution and other live agents remain unverified.

- Completed WB-154 in [technology choices](labs/ai-observability/TECHNOLOGY-CHOICES.md#compare-infrastructure-components).
  The offline comparison now distinguishes Grafana, Prometheus, Jaeger,
  Tempo and Loki by signal, deployment and privacy boundary. The local Jaeger
  integration tests passed; the other four products remain documentation-only.

- Completed WB-153 with [technology choices](labs/ai-observability/TECHNOLOGY-CHOICES.md).
  An offline CLI and source-linked guide compare ten AI observability options
  across roles, deployment and privacy. Local verification is distinguished
  from vendor documentation; tests check the command and comparison data.
  The broader infrastructure and coding-agent comparison remains open.

- Completed WB-152 in the [observability lab](labs/ai-observability/README.md#inspect-the-store-and-set-retention).
  Retention validates expiry candidates under a SQLite write lock and stops
  without partial deletion when an age or indexed value is invalid. Tests
  cover malformed and inconsistent timestamps, hook fail-open behavior, the
  cutoff and scheduled cleanup. Blocked cleanup can retain data longer than
  configured and requires an owner's decision.

- Completed WB-151 in the [observability lab](labs/ai-observability/README.md#group-synthetic-usage).
  Cost reports leave named task, session or model totals unknown when a call
  lacks that attribution, while retaining known subtotals and overall costs.
  A runnable fictional fixture and tests cover simple, dated and reconciled
  reports. Unobserved calls and incorrect supplied identities remain unknown.

- Completed WB-150 in the [observability lab](labs/ai-observability/README.md#inspect-the-store-and-set-retention).
  Privacy inspection and local export now share stored-row validation,
  including ID and timestamp consistency. The read-only privacy check bounds
  its snapshot and reports excessive stores as unavailable. Tests cover
  mismatched indexes, expired and oversized data, without exposing payloads.
  A clean local check does not verify remote export or future writes.

- Completed WB-149 with a [hands-on observability learning path](labs/ai-observability/LEARNING-PATH.md).
  Seven offline commands connect traces, correlation, interruption, skill
  attribution, cost and evaluation to an operator decision. The commands and
  documented observations were checked locally, as were the path's links.
  Learner trials and production integrations remain unverified.

- Completed WB-148 in the [observability lab](labs/ai-observability/README.md).
  The synthetic v1 store distinguishes identical event replays from conflicting
  reuse of an ID and preserves the first record. The demo and tests cover both
  outcomes, reopening the database and two concurrent conflicting writers.
  Events with different IDs still require separate correlation.

- Completed WB-147 in the [observability lab](labs/ai-observability/README.md).
  A subprocess experiment kills an open synthetic task after committing a tool
  span; reopening the store exposes its missing parent and leaves the task
  outcome unknown. Tests compare a completed run, invoke the CLI and check
  worker cleanup on timeout. Power loss and real agent recovery remain untested.

- Completed WB-146 in the [observability lab](labs/ai-observability/README.md).
  The offline task now traces two executed local functions and a deterministic
  mock provider, with explicit fictional usage. Tests exercise retries,
  missing usage, malformed responses, writer failures and database reopening.
  Real model calls, network timeouts and production telemetry remain unverified.

- Completed WB-145 in the [observability lab](labs/ai-observability/README.md).
  CLI, read-only MCP and local dashboard coverage reports show observed hook
  identity ratios and synthetic MCP parent-link states with explicit
  denominators. Empty denominators remain unknown. Tests cover missing,
  conflicting and duplicate links. The disposable Codex app-server probe
  also queried coverage and found its synthetic server parent unobserved;
  actual total activity is still unknown.

- Completed WB-144 in the [observability lab](labs/ai-observability/README.md).
  The doctor reports selected project hook registrations, optional package
  presence and sanitized exporter settings in JSON or readable form. Version
  probes are opt-in and isolated. Tests use disposable configurations and
  executables; trust, live hooks and backend delivery remain unknown.

- Completed WB-143 in the [observability lab](labs/ai-observability/README.md).
  An explicit local dashboard command validates the store before generating
  a private aggregate snapshot in the existing overview. Tests cover
  expiration, invalid rows, output permissions and identifier exclusion.
  This is a point-in-time local view; production coverage remains unknown.

- Completed WB-142 in the [observability lab](labs/ai-observability/README.md).
  The workshop overview combines three separately labelled synthetic sources
  for MCP timeouts, fictional costs and diagnosis checks. Production telemetry
  remains unknown. The build checks that the generated data matches each
  source; the page does not read live events or query a backend.

- Completed WB-141 in the [observability lab](labs/ai-observability/README.md).
  The read-only MCP server compares two synthetic traces, separating client
  attempts from server requests and reporting observed error rates and
  latency differences. Duplicate span IDs are ambiguous. A fresh timeout
  demo and stdio tests exercised the comparison; production coverage and
  performance regressions were not assessed.

- Completed WB-140 in the [observability lab](labs/ai-observability/README.md).
  A synthetic MCP call produced a validated local server event and a
  related client span queried in local Jaeger through the Collector. An
  invalid expired local event blocked the test exporter while the tool
  still succeeded. Remote delivery and production agents were not tested.

- Completed WB-139 in the [observability lab](labs/ai-observability/README.md).
  Explicit local JSON and CSV exports validate every row in a read-only
  snapshot before emitting unexpired metadata. An invalid expired row blocks
  both formats without partial output. Exports retain linkable pseudonyms;
  remote delivery and downstream retention were not tested.

- Completed WB-138 with a proposed [observability review skill](skills/observability-review/SKILL.md)
  and interactive Skill Byte. The exercise uses the tested hook demo to
  distinguish a paired observation, an incomplete call and an unlinked
  result. The skill guides an independent receiver check before retrying;
  no live agent review or learner outcome was measured.

- Completed WB-137 in the [observability lab](labs/ai-observability/README.md).
  The read-only MCP server can list and inspect bounded, unexpired synthetic
  traces without returning stored IDs or payloads. Local stdio tests checked
  linked and missing parents, error states, limits and unchanged SQLite
  bytes. Remote clients and production telemetry remain unverified.

- Completed WB-136 in the [observability lab](labs/ai-observability/README.md).
  A synthetic usage exercise reconciles explicitly shared SDK and gateway
  operation IDs, keeps a retry separate and marks conflicting or unlinked
  observations as unknown. Fictional prices are used; real source identity
  mappings, gateway collection and billing remain unverified.

- Completed WB-135 in the [observability lab](labs/ai-observability/README.md).
  During a controlled local outage, the Collector acknowledged four synthetic
  spans; after Jaeger started, all four were queried with matching IDs and
  parent links. No duplicate was observed during the short check. This does
  not establish exactly-once delivery or remote backend recovery.

- Completed WB-134 in the [observability lab](labs/ai-observability/README.md).
  After a clean local Jaeger restart, the memory backend returned zero of
  four synthetic spans and Badger returned all four with matching links.
  A fresh Badger directory returned none. Also disabled Jaeger self-tracing
  in the local test. The previous configuration attempted the standard
  local OTLP port during investigation. That connection was refused.

- Completed WB-133 in the [observability lab](labs/ai-observability/README.md).
  A local Jaeger 2.23.0 memory backend returned four synthetic spans sent
  through the Collector. IDs, links, service resource and span content
  matched. After Jaeger stopped, the query and export failed while the
  diagnostic continued. No remote or persistent backend was tested.

- Completed WB-132 in the [observability lab](labs/ai-observability/README.md).
  A directly instrumented synthetic skill records discovery, invocation,
  completion and failure in a disposable SQLite store. A completed
  version fails its independent diagnosis check. Missing and conflicting
  events remain incomplete or ambiguous. Hook reads do not imply execution.

- Completed WB-131 in the [observability lab](labs/ai-observability/README.md).
  After a forced local Collector restart during a 503 outage, the memory
  queue recovered zero of four acknowledged spans. File storage with
  `fsync` recovered all four, with matching IDs and parent links. This
  does not establish survival at every crash point or after host failure.

- Completed WB-130 in the [observability lab](labs/ai-observability/README.md).
  With a temporary loopback HTTP 503 outage, the local Collector's
  in-memory queue forwarded four distinct synthetic spans after recovery.
  With its queue and retry disabled, none arrived during the check. No
  Collector restart or persistent storage was tested.

- Completed WB-129 in the [observability lab](labs/ai-observability/README.md).
  A local Collector 0.167.0 forwarded four synthetic spans to a separate
  loopback verifier. After the Collector stopped, a diagnostic still
  returned the same result and the verifier received no new spans. No
  remote backend or production Collector configuration was tested.

- Completed WB-128 in the [observability lab](labs/ai-observability/README.md).
  `obs otel-demo` sends four synthetic SDK spans over OTLP/HTTP to a
  temporary loopback receiver. Parent links and restricted content are
  checked. Four HTTP 400 responses leave the diagnosis unchanged. No
  Collector or external backend was involved.

- Completed WB-127 in the [observability lab](labs/ai-observability/README.md).
  `obs diagnosis-demo` generates diagnoses from fictional messages and
  evaluates them against a separate fixture. The rules pass three cases.
  An always-retry baseline passes one. A changed rule fails its check.
  No AI agent or SAP system ran.

- Completed WB-126 in the [observability lab](labs/ai-observability/README.md).
  `obs evaluate` checks synthetic diagnostic labels against versioned
  cases. It reports execution separately, leaves missing answers unknown
  and rejects repeated cases. No model or human evaluation ran.

- Completed WB-125 in the [observability lab](labs/ai-observability/README.md).
  The workshop now asks learners to predict a fictional model price card,
  then compares it with the generated Python report. Four calls include a
  missing price and an unknown total. Browser checks cover three widths.

- Completed WB-124 in the [observability lab](labs/ai-observability/README.md).
  Dated fictional price cards are selected by synthetic model and date.
  Tests cover exclusive boundaries, overlapping periods and missing usage
  or rates. The original single-card report remains available.

- Completed WB-123 in the [observability lab](labs/ai-observability/README.md).
  `obs cost` groups synthetic usage by explicit task, session and model.
  A missing cached-token count leaves the total unknown while retaining
  the known subtotal. One fictional price card applies to all rows.

- Completed WB-122 in the [observability lab](labs/ai-observability/README.md).
  `obs cost-demo` compares two fictional workflows and calculates token
  estimates using invented rates. Tests cover cached input, missing usage,
  invalid values and the CLI. No model or provider billing was measured.

- Completed WB-121 in the [observability lab](labs/ai-observability/README.md).
  `obs privacy-check` counts invalid stored payloads without printing them
  or pruning expired rows. Tests cover an expired disallowed field, empty
  and unreadable stores, a symlink and CLI exit status. The schema check
  does not establish anonymity or inspect remote exports.

- Completed WB-120 in the [observability lab](labs/ai-observability/README.md).
  Trace timelines show the restricted handler outcome when recorded. Missing
  client and partial-trace outcomes remain unknown. The credit exercise
  compares those reports with a separate reopened ledger.

- Completed WB-119 in the [observability lab](labs/ai-observability/README.md).
  `obs trace-demo` renders both disposable credit trace trees with their
  ledger outcomes. Tests check parent links, redaction, missing events and
  the unchanged checkout event store. The exercise uses local MCP stdio.

- Completed WB-118 in the [trace viewer](labs/ai-observability/README.md).
  Trace selection uses a token derived from the stored pseudonym. Tests
  retain the intended selection when another trace expires and reject
  missing or ambiguous tokens. Tokens remain linkable within the store.

- Completed WB-117 in the [observability lab](labs/ai-observability/README.md).
  The terminal viewer lists local traces and shows a timeline and parent
  tree with report-local labels. Tests cover missing and duplicate parents,
  cycles, out-of-order events and the synthetic credit traces. Hook events
  remain in the separate hook timeline.

- Completed WB-116 in the [observability lab](labs/ai-observability/README.md#did-the-timed-out-tool-already-save-the-credit).
  Two dropped replies produced two real MCP client timeouts and one
  server error. Each restarted server left one credit. The original
  save times were simulated minutes six and three. Added a browser
  replay, separate client and server counts and a
  [retry review](skills/retry-review/SKILL.md) exercise. No remote
  payment or export ran. WB-117 covers incomplete traces.

- Completed WB-113 in [LAB-013](labs/return-deadline/README.md). The
  third builder case reuses delivery and duplicate checks for returns.
  Two paths saved two credits each, at simulated minutes three and ten.
  Only the relay met the five-minute deadline. The builder now rejects
  the late design and explains the latest start in the saved decision.
  Updated the [design skill](skills/workbench-compose/SKILL.md) and
  separated the builder question from the sensor exercise. No payment
  provider ran. WB-116 follows the lost reply across a tool boundary.

- Completed WB-112 in [LAB-012](labs/shared-sessions/README.md). Two local
  exports kept separate proposals. Host SQLite and local D1 emulation
  recovered one revision after restart, rejected a stale edit and kept
  two revisions after a delayed retry. Empty storage recovered none.
  Added a cost comparison with editable estimates and a
  [hosting review skill](skills/hosting-review/SKILL.md). The container
  run, cloud deployment and backup restore remain unverified.

- Completed WB-114 in [the order watch](labs/order-confirmation/ALERTS.md).
  After a restart at minute four, each durable design opened one alert at
  minute five when initially scanned at zero. With a first scan at three,
  the order clock opened at five and the saved scan at eight. Repeated
  checks produced no extra changes. Added an interactive timeline and an
  [alert review skill](skills/alert-review/SKILL.md). Times are simulated.
  The experiment records incidents locally without contacting a pager.

- Completed WB-111 in [LAB-011](labs/order-access/README.md). Sales could
  read R17 but could not release it even with both scopes. Dispatch saved
  one release and a repeat after restart added none. Local TLS 1.3 and
  signed JWT checks agreed with all 72 fixture decisions on Python 3.11
  and 3.15. Added an interactive exercise and an
  [access review skill](skills/access-policy-review/SKILL.md). No live
  OAuth grant or external order system was involved.

- Extended [LAB-006](labs/ai-observability/README.md) with session-scoped
  tool correlation, a hook timeline and automatic SQLite retention.
  A synthetic stdio run linked three server spans, including two errors.
  The installed Codex app server discovered six untrusted project hooks
  and called both local MCP servers. The hook commands were tested with
  fixtures. No interactive model turn or external export ran.

- Completed WB-110 in [LAB-010](labs/event-replay/README.md). Both the
  event feed and the SQLite row changes recovered P3 with the updated reader.
  Only P2 needed a backfill. After restart each register held three pickups
  and seven boxes. P4 was outside the batch. The [review skill](skills/event-replay-review/SKILL.md)
  checks the version owner and the cutoff. No external CDC connector ran.

- Completed WB-109 in [LAB-009](labs/order-contracts/README.md). The old
  till received 201 on the optional server and 422 for a missing channel on
  the required server. The original server rejected the updated till.
  Independent validators checked all three OpenAPI files and agreed on
  15 request decisions. The local HTTP test and SQLite replay covered
  repeated orders. Added a migration exercise and [API review skill](skills/api-contract-review/SKILL.md).

- Completed WB-108 in [LAB-008](labs/reservation-recovery/README.md).
  Before manual intervention, the checklist left seven units free. The
  saga released two units and stopped with €120 owed and Payments responsible.
  After a lost reply, a new Python process confirmed the saved refund.
  Both paths ended with one release, one refund and R-18's hold intact.
  The offline replay and [process review](skills/distributed-process-review/SKILL.md)
  use synthetic SQLite records. No payment provider was involved.

- Completed WB-107 in [LAB-007](labs/retry-policy/README.md). The local
  simulation saved three packing tasks in seven calls at second six with
  a circuit breaker. Immediate retries took 19 calls and finished at
  second five. The breaker missed the rush deadline. Each policy stopped
  the invalid order after one call. Added a [review skill](skills/retry-review/SKILL.md)
  and four offline scenarios with request logs. Timings use a virtual clock.

- Added keyed local hook correlation, access-triggered event retention, a Codex hook adapter and an optional read-only MCP health tool. Live agent hook setup remains unverified.

- Added a restricted v2 hook-event schema, opt-in Claude metadata adapter and checkout-scoped SQLite event store. Hook configuration and live integration remain unverified.

- Added LAB-006, an offline synthetic observability trace with an allowlisted event envelope, temporary SQLite storage and a basic environment doctor.

- Completed WB-106 in [LAB-005](labs/model-import/README.md). Structurizr
  parsed the DSL and bpmn-js and Archi returned editable exports. All 15
  BPMN flows, 43 ArchiMate relationships, 11 explicit C4 links and three
  outcomes passed the scoped checks. Added an Apple silicon launcher, a
  model review Skill Byte and a local BPMN comparison exercise. A deliberate
  label swap failed the comparison with both f-13 and f-14 identified in the browser.

- Added [The missing minute](labs/sensor-handoff/README.md), a local Mac launcher,
  a seventh [skill](skills/sensor-lab/SKILL.md), a decision challenge and dated
  reports. A cold start exposed a timing assumption in the Kafka expiry probe.
  It now waits for deletion before sending the marker. The original recordings
  remain unchanged. A fresh run passed all 18 cases. EMS remains a plan.

- Completed WB-105 with the agreed EMS plan scope. [LAB-004](labs/sensor-handoff/README.md)
  records five local cases per broker on Kafka 4.1.1, RabbitMQ 4.4.1 and
  HiveMQ CE 2026.6 plus three HiveMQ-to-Kafka bridge runs. WB-115 tracks
  live EMS verification. The offline workshop checks and replays saved traces.
- Added [Skill Bytes](skills/BYTES.md) for all six skills, with diagrams,
  configuration, prompts, runnable checks and questions for practice.

- Completed WB-104 with [a decision defence](exercises/decision-defence/README.md),
  a first attempt, a surprise constraint, a guided revision and a reusable
  [scorecard](exercises/decision-defence/scorecard.md). The worked examples
  scored 3 and 8 out of 8 by design. They are illustrations. Browser checks
  verified the workflow and export. No learner performance was measured.

- Completed WB-103 in [LAB-003](labs/worker-race/README.md). The
  [race tests](labs/worker-race/test_race.py) compare two independent
  writers using an early read, a unique key and a guarded insert. In 30
  local repetitions on SQLite 3.54.1, all 180 races met their expected
  row counts and outcomes. In the guarded conflicts, two boxes won seven
  times and five boxes won 23 times. Scheduling can change these counts.
  The separate lock probe reported busy with zero rows and no retries.

- Completed WB-102 in [LAB-002](labs/pickup-recovery/README.md). A disputed
  pickup stays on hold. A recorded lead decision allows one release of the
  approved quantity. [Tests](labs/pickup-recovery/test_pickups.py) cover
  rejected approval, wrong quantity, restart, replay and preserved evidence.
- Added the pickup replay, a four-product discussion including TIBCO EMS,
  and a header-free export for future integration with the main site.

- Added a manifesto, a baseline review, a development backlog and a local
  workshop with two demos, four selectable blocks and draft decision exports.
- Added LAB-002 for a missing pickup and a disputed quantity. PAT-003 and
  PAT-004 cover reconciliation and the exception register.
- Added four work skills alongside the two review skills. Linked all six
  from the project discovery folder.
- Added a local build cycle, design questions, ranked tasks and a CI check.
  Fixed the payment diagram and checks for the success outcome and key C4
  handoffs.
- Completed WB-101 in the [order lab](labs/order-confirmation/README.md).
  The [fixed-clock tests](labs/order-confirmation/test_overdue.py) cover
  an alert at minute five, recovery at minute seven and quiet healthy work.
  The clock lives in memory. WB-114 covers restarting the monitor.
- Added a source-informed Kafka, TIBCO EMS, RabbitMQ and HiveMQ decision project and exercise; broker experiments remain future work.

## 0.2.0 — 2026-12-16

- Modelled a synthetic Order-to-Cash process in C4, BPMN and ArchiMate.
- Added editable exchange files, a traceability map and nine model-checker tests.
- XSD-validated the two XML files locally using upstream schema copies.
- Added a notation decision guide, architecture-model-review skill and CI checks.

## 0.1.0 — 2026-12-16

- Initial knowledge structure and agent contract.
- SQLite-backed order confirmation failure experiment.
- Idempotency, outbox, blind retry, integration decision guide and model.
- Catalog validator and reproducible unit tests.

## Unreleased — technology practice foundation

- Add technology learning path, initial radar and Factory workflow.
- Add synthetic local order API and unit tests. At branch creation runtime
  verification was pending; the merge later ran the tests and checked the
  three HTTP responses on loopback. Client collections remain unverified.
