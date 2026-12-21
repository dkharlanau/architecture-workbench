# Choose an observability component

**Decision:** an architect needs to trace an AI-assisted integration without
sending business data to an unapproved service. Which component is necessary?
The platform owner sets the data boundary and operates the chosen services;
the application owner decides which operations need instrumentation.

Review date: **21 December 2026**. This is a documentation comparison, not a
compatibility certificate. Features, licenses, pricing, defaults and SDK
support change. Use the linked sources and inspect the exact release before
making a deployment decision. No vendor product is enabled by this page.
This comparison covers ten AI observability options and five infrastructure
components. See [agent integrations](AGENT-INTEGRATIONS.md) for the separate
coding-agent comparison and its unverified boundaries.

The machine-readable comparison is available offline:

```sh
python3 tools/workbench.py obs capabilities
python3 -m unittest discover -s tests -p test_obs_capabilities.py -v
```

The command reads the checked-in [comparison](capabilities.json); it does not
inspect installed software, query a service or verify the cited claims live.
For local executable and configuration detection use `obs doctor` separately.
The comparison identifies what has actually been exercised in this Workbench.

## Start with the boundary

```mermaid
flowchart LR
  A[Agent or application] --> B[Instrumentation or hooks]
  B --> C[Local validation and store]
  B -. optional OTLP .-> D[Collector]
  D -. approved export .-> E[Trace backend]
  A -. optional model request .-> F[Model gateway]
  F -. optional telemetry .-> E
```

An instrumentation library produces observations. A Collector receives,
processes and forwards configured signals. A backend stores and queries
them. A model gateway sees requests that pass through it; it cannot by itself
see every local tool call or skill invocation. These are different jobs, not
interchangeable products. An OTLP endpoint does not guarantee that every
vendor attribute, semantic convention, authentication scheme or query is
compatible: test the particular producer and backend.

## Compare AI observability options

| Option | Main job and an appropriate trigger | Local Workbench evidence |
|---|---|---|
| [OpenTelemetry and Collector](https://opentelemetry.io/docs/collector/) | Common instrumentation and a configurable trace, metric and log pipeline when multiple services need shared telemetry. | Synthetic Python traces passed through a local Collector to Jaeger; other signals and production deployment are unverified. |
| [Langfuse](https://langfuse.com/docs/observability/data-model) | AI trace analysis and evaluation when a team needs an application-level backend. Native SDKs and OTLP are documented. | Not locally tested here. Its [Codex plugin](https://langfuse.com/integrations/developer-tools/codex) reads transcripts and can send prompts, tool inputs and outputs. |
| [OpenLLMetry](https://www.traceloop.com/docs/openllmetry/introduction) | OpenTelemetry-based instrumentation for supported AI libraries; useful when an instrumentor matches the application's stack. | Not locally tested here. [Review content capture and SDK telemetry](https://traceloop.com/docs/openllmetry/configuration). |
| [OpenInference](https://github.com/Arize-ai/openinference) | AI-specific instrumentation and attributes on OpenTelemetry; useful when its framework integration fits. | Not locally tested here; a backend and privacy policy are separate choices. |
| [Arize Phoenix](https://arize.com/docs/phoenix) | Trace analysis, evaluations and experiments, including a self-hosted option. | Not locally tested here. The server's ELv2 and its Apache-licensed client packages have different terms. |
| [MLflow Tracing](https://mlflow.org/docs/latest/tracing/index.html) | Tracing within an MLflow workflow; consider when a team already operates MLflow. | Not locally tested here. [Self-hosting guidance](https://mlflow.org/self-hosting) describes server and storage options. |
| [LiteLLM](https://docs.litellm.ai/docs/observability/callbacks) | Model gateway or SDK callbacks when the team needs visibility over routed model calls. | Only fictional gateway records are used here; the gateway itself was not locally tested. Its callbacks can send input and output data. |
| [LangSmith](https://docs.langchain.com/langsmith/self-hosted-shared-responsibility) | Agent tracing and evaluation platform; consider when its integrations and operating model fit the team. | Not locally tested here. Self-hosted features and external model processing depend on deployment and entitlement. |
| [Weave](https://docs.coreweave.com/products/wandb/weave) | Agent traces, metrics and evaluation for a team using its SDKs or supported integrations. | Not locally tested here. Verify current service, SDK and deployment terms. |
| [Helicone](https://docs.helicone.ai/getting-started/quick-start) | Gateway and model-request observability when calls pass through its selected route. | Not locally tested here. Its hosted quickstart uses a service account and API key. |

The [comparison data](capabilities.json) also describes signals, languages,
deployment, license questions, integrations and privacy boundaries. A stated
language or protocol is not a promise that a particular framework version is
supported. Unknown terms are marked for review. For example, Langfuse's
[self-hosting overview](https://langfuse.com/resources/engineering/open-source-llm-observability)
distinguishes the MIT-licensed core from separately licensed enterprise
features; Phoenix's documentation distinguishes its server and client terms.

## Compare infrastructure components

| Component | What it does | What this Workbench has verified |
|---|---|---|
| [Grafana](https://grafana.com/docs/grafana/latest/datasources/) | Queries and displays metrics, logs and traces from configured data sources; it does not replace the stores those sources query. | Not locally tested here. |
| [Prometheus](https://prometheus.io/docs/introduction/overview/) | Collects metrics as time series, commonly by scraping targets; it is not a general-purpose log or trace store. | Not locally tested here. |
| [Jaeger](https://www.jaegertracing.io/docs/2.23/architecture/) | Receives and queries distributed traces using a selected storage backend. | Local synthetic traces were queried in Jaeger 2.23.0 after passing through Collector 0.167.0. Memory and a clean Badger restart were compared; remote and production behavior remain unverified. |
| [Grafana Tempo](https://grafana.com/docs/tempo/latest/introduction/architecture/) | Ingests and queries traces; deployment and storage choices depend on scale. | Not locally tested here. |
| [Grafana Loki](https://grafana.com/docs/loki/latest/get-started/overview/) | Aggregates and queries logs, indexing stream labels and storing log content in chunks. | Not locally tested here. |

For example, an operator investigating a slow tool needs a trace with a
recorded tool span; a metric can show a trend but not reconstruct a missing
span. Logs can add context if they were collected and correlated. A Grafana
dashboard can query those sources, but a dashboard alone does not create the
missing observations. Metrics labels, span attributes and log bodies can all
carry sensitive data. Loki's label-only index does not mean that log bodies
are discarded. Decide what to collect, who can query it and when it expires.

**Try it:** run `python3 tools/workbench.py obs interruption-demo` and inspect
the one surviving tool span. A tool span exists, but its missing parent leaves
the task outcome unknown. The demo does not start Grafana, Prometheus, Tempo
or Loki, and one synthetic interruption cannot establish a real error rate.
For the separate, opt-in local backend exercise, follow
[Jaeger verification](README.md#verify-ingestion-in-a-local-backend).

## A small default and a decision exercise

**Default for this lab:** keep opt-in metadata in the local SQLite store.
Use the synthetic offline demos first. Add the optional OpenTelemetry SDK,
Collector and local Jaeger only for a question that needs cross-process
traces and a backend query. No remote exporter is enabled automatically.
If the existing platform already answers the question, using it can be simpler
than operating another backend. Doing nothing is valid when collecting even
linkable metadata is outside the agreed scope.

**Predict:** a gateway records two model attempts, but an agent executes a
local tool between them. Can the gateway's request log prove the local tool
finished? Run the two local exercises:

```sh
python3 tools/workbench.py obs demo
python3 tools/workbench.py obs usage-reconcile labs/ai-observability/usage-overlap.json
```

The first creates local tool spans around actual functions; its provider is a
deterministic mock. The second reconciles fictional SDK and gateway records
only where their supplied IDs agree. Neither starts a gateway, calls a real
model or verifies a vendor backend. A gateway record alone cannot prove that
the separate local function finished. Check the tool's own observation and,
for a business write, the receiving system before retrying.

Before adoption, select an owner and test: exact release and language
compatibility; content capture and redaction; data residency and retention;
authentication and access; failure and recovery; licensing and operational
cost. Check a known synthetic trace at the final query boundary, not only an
export acknowledgement. [Run the local verification exercises](README.md#verify-ingestion-in-a-local-backend)
and use the [observability review skill](../../skills/observability-review/SKILL.md)
to record the remaining unknowns. Remote ingestion, production recovery and
human review have not been verified by this comparison.
