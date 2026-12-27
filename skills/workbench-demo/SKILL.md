---
name: workbench-demo
description: Prepare or rehearse an Architecture Workbench demo with a live SQLite run, an offline replay and a short speaker script for a chosen audience.
---

# Show the failure first

For a quick rehearsal, use the [decision inventory](../../decision-playbooks/decision-inventory.md).
Open the case, read the three steps and ask for a prediction. Keep the
result hidden until the audience has a reason for its choice. If the
card says **Plan only**, present the unanswered question and the missing
evidence. A different broker's trace cannot fill that gap.

Read [the catalog](../../catalog.json) and the matched lab. Choose orders for
a lost reply or pickups for a missing task and a conflict. Choose race for two simultaneous requests.
For race, use `python3 tools/workbench.py demo race --json` or the recorded
`.workbench/race-demo.html`. Pause after both reads, reveal the writes and
compare the guarded result for matching and conflicting quantities. Check whether
the audience cares about a business decision or a technical boundary.

From the project root run `python3 tools/workbench.py cycle`. If it fails,
report the failing check. An older HTML file may show a previous run.
Use `python3 tools/workbench.py demo orders --json` or the pickups variant
for fresh numbers. The offline file replays an earlier run.

For WB-113 open .workbench/returns.html or run
`python3 tools/workbench.py demo returns`. Use the
[returns script](../../labs/return-deadline/README.md) to ask which credits
are on time. In the builder replace the outbox with reconciliation, then
move the deadline from five to ten minutes. Ask what happens if the
worker starts one minute later.

For WB-116 open .workbench/credits.html. Use the
[MCP timeout script](../../labs/ai-observability/README.md#did-the-timed-out-tool-already-save-the-credit).
Hide the server results while asking what the client knows. Reveal the
ledger before the retry. End by comparing the first credit times. Label
the browser replay as recorded. A fresh run needs the optional MCP SDK.

For a fresh broker run use [sensor-lab](../sensor-lab/SKILL.md) and the dated report.
For the WB-105 reference replay open .workbench/sensors.html and follow [the sensor script](../../labs/sensor-handoff/README.md).
Use `python3 tools/workbench.py demo sensors --json` for recorded data.
Compare early acknowledgement with a retry. Exclude the control message.
The cycle checks stored traces only. Present EMS as a plan.

For WB-106 open .workbench/models.html. Follow [the import demo](../../labs/model-import/README.md). Ask which end event a failed match reaches before swapping the labels.

For WB-104 open `.workbench/examples.html` for a worked demonstration.
Use [the defence lesson](../../exercises/decision-defence/README.md).
Show the Boundary and Evidence tabs, then compare the two answers. Describe
the scores as illustrative. For an independent trial start with
`.workbench/defence.html` and keep the examples out of sight.

For LAB-006 run `python3 tools/workbench.py obs hook-demo` and ask which
result belongs to session B. Follow [the MCP exercise](../../labs/ai-observability/README.md)
in an isolated Python environment. Predict failures, compare the three
parent IDs and read the server counts. Keep hook reports separate from
server request counts. Do not enable hooks or inspect personal telemetry.

For WB-112 open Hosting. Predict B’s first save after A’s lost reply.
Use [the shared session guide](../../labs/shared-sessions/README.md).
Show the empty storage control, then change the hourly rate to €15.
Describe the Worker run as local emulation. Ask for Docker evidence
before claiming the volume survived container replacement.

For WB-114 open Alerts or run `python3 tools/workbench.py demo alerts`.
Use [the clock comparison](../../labs/order-confirmation/ALERTS.md). Invite
a prediction before moving the first scan from zero to three. Pause at
minute six. Ask the operator to check the receiver before retrying.

For WB-111 open Order access. Ask which caller may release R17.
Use [the access lab](../../labs/order-access/README.md) to compare a
broad grant with the local Reader role. Then show the one saved release.
Keep the offline policy results separate from the optional TLS test.

For WB-110 open Replay or run `python3 tools/workbench.py demo replay`.
Follow [the warehouse feed](../../labs/event-replay/README.md). Ask which
record needs an upgraded reader. Switch to CDC and compare the two cutoffs.
Finish with the second replay and count any new writes.

For WB-109 open API contracts or run `python3 tools/workbench.py demo contracts`.
Follow [the till upgrade](../../labs/order-contracts/README.md). Pause for the
first deployment choice, compare old and new requests, then reveal the queued
retry. Count saved orders and pending intents separately.

For WB-108 open Reservations or run `python3 tools/workbench.py demo reservations`.
Use [the cancellation exercise](../../labs/reservation-recovery/README.md).
Pause before checking the payment ledger. Ask why one release and one
refund can still leave a case open. Compare the two paths before anyone acts.

For WB-107 open Retry lab or run `python3 tools/workbench.py demo retries`.
Use the [packing queue script](../../labs/retry-policy/README.md). Pause for
a prediction, reveal the seven calls, then switch to Rush order. Finish
with the lost reply question. This replay uses a virtual clock.

For the Orders and Pickups labs, prepare a three-minute script with these cues.

1. Give the business rule. Invite one prediction before showing any result.
2. Use **Start demo** and pause at the failure. Name the last saved record.
3. Reveal the table. Read one number and explain what the number leaves out.
4. Open **Build a solution**. Remove one block, explain the gap and restore
   the lab design. Finish with a decision the audience can challenge.

Give the presenter the exact commands, a fallback table from the observed
run, a likely question and a short answer. If execution is unavailable,
label any expected values as predictions. Keep the session local unless
sharing is requested. Use synthetic examples throughout.
