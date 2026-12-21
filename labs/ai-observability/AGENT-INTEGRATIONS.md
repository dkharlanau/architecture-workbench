# Compare coding-agent observability

**Decision:** the platform owner wants to understand why an agent tool call
is missing. Which events can the installed client actually report, and which
facts need a separate check? The application owner confirms the business
effect; the platform owner controls collection and access.

This comparison was reviewed against public documentation on **21 December
2026**. Client versions, execution surfaces and enterprise settings differ.
A documented mechanism is not proof that it is enabled, supported by the
installed version, complete or delivered to a backend. Check the exact
release and deployment before making a decision.

```sh
python3 tools/workbench.py obs inspect
python3 tools/workbench.py obs inspect codex
python3 tools/workbench.py obs doctor --human
```

`inspect` reads a checked-in [comparison](agent-capabilities.json); it does
not run agents, inspect configuration or contact a service. Select `codex`,
`claude`, `copilot`, `opencode`, `gemini` or `codemie`. The separate doctor
detects certain executables and selected Codex and Claude project files;
it does not establish hook trust, execution or backend delivery. It does not
inspect CodeMie configuration or access a CodeMie server.

## What can each integration observe?

| Agent | Documented mechanisms and limits | Workbench evidence |
|---|---|---|
| [Codex](https://developers.openai.com/codex/hooks/) | Trusted project hooks and configurable telemetry are documented. A [separate Langfuse plugin](https://langfuse.com/integrations/developer-tools/codex) reads session transcripts and can capture prompts and tool content. | Synthetic hook processes are tested. A disposable app-server probe on Codex 0.179.0-alpha.5.1 found six untrusted hooks and preserved context for one synthetic MCP call; it did not run a model turn or prove trusted interactive hooks execute. |
| [Claude Code](https://code.claude.com/docs/en/hooks) | Lifecycle and tool hooks, including failures, have event-specific payloads; [OpenTelemetry](https://code.claude.com/docs/en/monitoring-usage) is separately configurable. | Synthetic payload parsing and local hook processing are tested. A live Claude session and native export remain unverified. |
| [GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/hooks) | Hooks differ by CLI, cloud, app and editor surface. The shared runtime documents [OpenTelemetry](https://docs.github.com/en/copilot/reference/enterprise-administrators/opentelemetry-reference); settings and signals vary by client. | The doctor can detect an executable. No Copilot adapter or live telemetry integration has been tested here. |
| [OpenCode](https://opencode.ai/docs/plugins/) | Project and package plugins and [MCP servers](https://opencode.ai/docs/mcp-servers/) are documented. Verify the installed release's event and exporter contracts. | The doctor can detect an executable. No OpenCode adapter or live telemetry integration has been tested here. |
| [Gemini CLI](https://geminicli.com/docs/hooks/reference/) | Lifecycle, model and tool hooks have their own JSON and exit-code contract; [OpenTelemetry](https://geminicli.com/docs/cli/telemetry/) is separately configurable. | The doctor can detect an executable. No Gemini adapter or live telemetry integration has been tested here. |
| [AI/Run CodeMie](https://docs.codemie.ai/user-guide/codemie-cli/) | Public documentation describes a multi-agent CLI, local statistics and MCP integration. Enterprise availability and server features depend on the deployment. | Public documentation only. This Workbench does not inspect CodeMie configuration or contact its server. |

These are different contracts. For example, a Gemini tool hook can receive
raw arguments and results; Copilot documentation warns that hook support
differs by surface. Treat a missing field as unknown. Do not equate an event
name, a skill file read or a configured hook with successful execution.
Even a matching pre-tool and post-tool pair does not prove a remote system
committed a business change.

## Exercise: do not join by tool name alone

**Predict:** if two sessions reuse a tool ID and a result has no session,
can the result be assigned safely? Run:

```sh
python3 tools/workbench.py obs hook-demo
python3 tools/workbench.py obs inspect claude
```

The synthetic hook demo reports one paired call, one incomplete call and one
unlinked event. The inspector explains Claude's documented mechanisms but
does not claim a live Claude session produced those records. Before retrying
a real write, ask the receiving system's owner to check the business key and
the service's idempotency contract. See the [detailed hook exercise](README.md#try-this-first)
and [review skill](../../skills/observability-review/SKILL.md).

## Choose an integration deliberately

1. Name the agent, client surface, version, project and owner. Determine
   which lifecycle event and identifier are documented for that combination.
2. Review what the hook or native exporter receives, stores and sends. Hook
   input may contain prompts, paths, arguments or results even if an adapter
   discards them. Keep collection opt-in and use synthetic markers first.
3. Confirm a trusted handler ran, then separately verify local storage,
   export and a query at the intended backend. Record the last verified
   boundary and any missing observations.
4. Recheck behavior after upgrades and under failure. Do not turn on a global
   setting, remote destination or corporate integration as a side effect of
   this exercise.

The Workbench's restricted Codex and Claude adapters share a local event
model, not a claim that all agent payloads are identical. The examples do
not measure real token use, skill completion, enterprise coverage or the
behavior of an untested deployment.
