# Skill Bytes

Open a session in the repository root. Each skill is a set of instructions in skills/<name>/SKILL.md. Its description tells the assistant when to use it. Its steps define inputs, decisions, checks and a result. The project discovers the same files through .agents/skills. If a shortcut is missing, ask the assistant to read that file and follow it. You can also do each exercise yourself.

Run python3 tools/workbench.py cycle and open .workbench/skills.html for the interactive edition. Commands use the repository root. Replace the example ID, time limit, owner and record with synthetic details from your project. Keep real customer data and credentials out of prompts.

### Find your starting point

- **Learn a concept** · In Show demo, use Teach. Orders shows a missing reply. Pickups shows a missing request. Compare what the sender knows with what the receiver saved. Find another example by symptom with python3 tools/workbench.py find missing.
- **Build a solution** · Use Design. Read decision-playbooks/reliable-integration.md, then choose blocks from patterns. Remove one block and check the gap. Compare a simpler approach in technology-comparisons/sync-vs-async.md. Use templates/adr.md to record your choice.
- **Returns** · Use Design. Keep the duplicate check. Switch from a relay to a list comparison. Check both credits at five minutes and again at ten.
- **MCP timeout** · Use Review retries. Separate what a caller observed from what the server saved. Check which credit missed the deadline after restart.
- **Missing agent evidence** · Use Review observability. Match hook observations within a session and decide what a missing result can prove before checking the receiver.
- **Release P3** · Use Review a process. Predict what a picker may do and what requires the warehouse lead. Compare the saved decision with the release count. A simulated role still needs a real identity check in a project.
- **Two workers** · Use Review a process. Compare the two writes with anti-patterns/blind-retry.md. Decide which failures allow another attempt and which need a person.
- **Hosting** · Use Review hosting. Compare two independent drafts with a shared revision. Predict the outcome of a stale edit before comparing the cost of each option.
- **Alerts** · Use Review alerts. Restart the watch just before the deadline. Try a late first scan and distinguish the time due from the time an alert opened.
- **Order access** · Use Review access. Decide whether a valid token is enough to release R17. Keep the caller and scope fixed and change the site.
- **Replay** · Use Review a replay. Compare a missing approval with an unreadable approval. Switch to row changes and decide how much a draft proves.
- **API contracts** · Use Review an API. Keep the old till unchanged while you switch servers. Then send the new request to the original server. Which deployment order works in both directions?
- **Reservations** · Use Review a process. Follow R-17 through the warehouse, payments and the case record. Explain why R-18 keeps its unit and why Payments can still own a case after the refund is saved.
- **Retry lab** · Use Review retries. Predict which policy saves three tasks within ten calls. Switch to Rush order and find the first probe that would arrive too late.
- **Review models** · Compare the views in technology-comparisons/architecture-notations.md. Open the Order-to-Cash pack under reference-architectures. Follow one exception to its final owner.
- **Defend a decision** · Start with an unseen case and no assistant. Save the first answer before giving a hint. Ask for an alternative, a risk, a test and a reason to change the decision. Use exercises/decision-defence/scorecard.md to record exact quotes. Use Teach for feedback after scoring.
- **Sensor lab** · Use Present. Compare the traces in labs/sensor-handoff with the design in projects/messaging-platforms. Read sources/README.md before making a product claim. Label each claim as observed, documented or still open.
- **Improve the library** · Use Improve. MANIFESTO.md gives the principles. ROADMAP.md explains priorities. Choose one task in BACKLOG.md and follow factory/README.md. Keep proof in the lab and a summary in CHANGELOG.md.

### Apply a skill in another project

Keep the Workbench open as a reference. Give the skill a small synthetic case. For example, “A repair ticket T7 arrives twice. The service desk owns the record. We need one appointment within ten minutes. Compare both booking IDs.” Replace the business rule and the evidence in the prompt. Run Workbench commands here and run the project’s own acceptance checks in its test environment.

Use Teach to predict the second booking, Design to choose a guard and Review a process to check what happens after a timeout. Ask Review models to find the system that owns the slot. Use Present to show both attempts and Improve to capture one unanswered question. If the booking service cannot return a saved appointment, record that gap before promising safe retries.

## workbench-guide
### Title
Explain a missing pickup
### Purpose
A warehouse expects three pickups. The incoming messages contain P1 twice and P3 once. Ask a colleague what the count of three proves. This skill turns a business question into a small experiment.
### Diagram
Expected P1 P2 P3 → Compare IDs → P2 missing → Check P3 quantity
### Principle
Start with a prediction. Compare each expected ID with the saved tasks. Then compare the values. Even a complete set of IDs can hide a wrong quantity.
### Configure
Choose Pickups in Show demo. Give the guide an audience, a time limit and a rule that must always hold. Use one task per approved pickup with the approved quantity. Ask it to wait before revealing results.
### Prompt
Use $workbench-guide for a two-minute warehouse lesson. Show P1, P2 and P3. Ask me which proof is missing before you show the saved tasks. Then change the quantity.
### Try
python3 tools/workbench.py demo pickups
### Check
Find the missing P2 and the dispute on P3. In Release P3, keep the task on hold until the lead records a decision. Repeat the release and count saved releases. Expect one.
### Explain
Why can a duplicate check miss a missing task? It only sees requests that arrive. The warehouse needs an independent list of expected pickups to find the gaps.

## hosting-review
### Title
Decide where a team should keep shared work
### Purpose
Two facilitators save different versions of an order design. One reply disappears. Decide which copy the team can trust after a restart and who will recover it.
### Diagram
Set the sharing rule → Repeat a lost save → Check the latest revision → Price eligible options
### Principle
A replacement service can only reopen the state it can still reach. A stable request ID recognises a retry. The expected revision protects another editor’s work. A separate restore check is needed for storage loss.
### Configure
Open Hosting. Keep the shared revision requirement. Change the hourly cost from 50 to 15 euros. Then disallow external hosting. Compare the result with a manual handoff at low volume.
### Prompt
Use $hosting-review to compare two local drafts, one container with a volume and a managed service. Ask me who owns recovery before showing the costs. Keep measured outcomes separate from estimates.
### Try
python3 tools/workbench.py demo hosting --rate 15
### Check
At 20 sessions per month and €15 per hour the two shared options tie at €1,140 for year one. The original local workflow still needs manual reconciliation. A repeated save preserves revision one and the stale edit needs a refresh.
### Explain
What if the process returns with an empty database? A healthy process can show no revisions. Ask for a restore test with a known revision and a maximum acceptable gap.

## alert-review
### Title
Decide when waiting becomes an incident
### Purpose
An order is five minutes old. The monitor has only seen it for two minutes. Decide what the team promised to measure and what survives a restart.
### Diagram
Save the order → Observe pending work → Open one alert → Verify the reply
### Principle
A saved observation remembers the first scan. A commit timestamp also covers the wait before that scan. Either clock needs a running monitor to open an alert. The deadline can pass while nobody is looking.
### Configure
Open Alerts. Predict three opening times for Quick recovery. Switch to First scan at 3. Move the timeline to minute six and compare saved confirmations with pending replies.
### Prompt
Use $alert-review to test a five-minute deadline. The monitor restarts at minute four. Ask me which clock to use and how to clear the alert safely after a lost reply.
### Try
python3 tools/workbench.py demo alerts
### Check
With a first scan at three, the commit clock opens at five, the saved scan at eight and memory at nine. A repeated scan produces no extra change. With a first scan at six, the commit deadline was five but the alert opens at six.
### Explain
What if a tool call has no result event? The observer can report a gap. Check the receiving system by call ID before concluding that work failed or sending it again.

## access-policy-review
### Title
Explain a denial after a successful sign-in
### Purpose
Two services can connect to the order API. One may read a North order and the other may release it. Find the evidence that gives each service permission.
### Diagram
Verify the connection → Check the token → Match its certificate → Apply the order rules
### Principle
The certificate identifies the peer. The token limits what the caller may request. The order service also checks its own role directory, the saved site and the current order state.
### Configure
Open Order access. Start with Sales with both scopes and Release. Switch to Dispatch. Keep the action fixed and compare the three orders.
### Prompt
Use $access-policy-review to help me predict who may release R17. Ask what changes when Dispatch moves to R18 and R19. Give the answer only after I explain which check I expect to fail.
### Try
python3 tools/workbench.py demo access
### Check
Sales can read R17. Only Dispatch with the release scope can release it. The South order fails the site check. The held order fails the state check. Repeating the saved release adds no write.
### Explain
What changes if a gateway terminates mutual TLS? The service sees its direct peer. Ask how the gateway verifies the original caller and how the next service can trust that decision.

## event-replay-review
### Title
Repair a gap without inventing an approval
### Purpose
The warehouse expects three tasks. The reader saved one. Decide which pickup needs an approved copy, which needs a reader upgrade and which belongs to a later batch.
### Diagram
Freeze the approved list → Read both versions → Compare IDs and units → Restore confirmed gaps
### Principle
A replay reads retained inputs again. A backfill restores missing data from another trusted copy. A draft row cannot prove approval. An unreadable record may already contain the fact you need.
### Configure
In Replay, choose Business events. Note the last included position. Inspect the received records. Switch to Row changes and find the same approval in a different sequence.
### Prompt
Use $event-replay-review for the warehouse case. Ask me to classify P2, P3 and P4 before revealing the approved quantities. Then challenge my decision by allowing a later correction to P3.
### Try
python3 tools/workbench.py demo replay --json
### Check
The mixed reader saves P1 and P3 before repair. Only P2 needs a backfill. P4 is outside the snapshot. Reopening the target and replaying both versions should add no tasks.
### Explain
What if the only list available is today's live table? It can include later approvals or changed quantities. Ask the data owner for the earlier snapshot or a reliable way to reconstruct it before repairing history.

## api-contract-review
### Title
Release an API while old tills still sell
### Purpose
Stores need a month to update their tills. The API team wants orders to include a sales channel today. Find which server can keep taking both kinds of order.
### Diagram
Keep an old request → Change the server → Count saved orders → Reverse the rollout
### Principle
Check what a sender can produce against what each receiver accepts. An optional field protects a caller that omits it. A strict older receiver can still reject a caller that adds it.
### Configure
Open API contracts. Start with Old till and Optional. Switch to Required, then try New till against Original. Use a fresh store for each pair. Use the separate replay to inspect a repeated order ID.
### Prompt
Use $api-contract-review to teach me the till upgrade. Ask me to choose the first deployment before you show the matrix. Then test my rollback with a queued order from an old till.
### Try
python3 tools/workbench.py demo contracts
### Check
The optional server creates one order for either valid client on a fresh store. Required rejects the old request and Original rejects the new one. A null channel also fails on Optional. In the replay a rejection can coexist with an earlier saved order.
### Explain
Why keep the optional version available after the upgrade? If an old till reconnects or a queued request returns, it still needs a server that understands its request. Rolling all the way back to the original version would reject updated tills.

## retry-review
### Title
When is it safe to send again?
### Purpose
A packing service stops saving tasks for five seconds. The warehouse needs three valid tasks by second eight. Each extra call uses capacity. Decide when waiting helps and when it costs a shipment.
### Diagram
Check the reply → Identify the saved effect → Limit attempts → Assign pending work
### Principle
A temporary rejection before a write allows a bounded retry. A missing reply leaves the write uncertain. Check the receiver by order ID before deciding what to repeat.
### Configure
Open Retry lab. Count the invalid order in the ten-call target. Pick a policy before you reveal the table. Change the deadline in Rush order and predict again.
### Prompt
Use $retry-review to teach me the packing case. Wait for my prediction. Then show the probe times, change the deadline and ask what I would do if A lost its reply after the write.
### Try
python3 tools/workbench.py demo retries --outage 1 --deadline 2
### Check
The budget saves all three tasks with seven calls. The breaker makes only three calls and saves nothing. Its first probe would come at second three. D needs a correction from the order owner.
### Explain
Why can lower traffic be a bad result? A quiet service can hide a queue that stopped too early. Check the saved task IDs and the deadline together with call volume. In MCP timeout, explain why two callers can see the same timeout while only one credit is late.

## workbench-compose
### Title
Choose the smallest useful design
### Purpose
An order is saved but the confirmation never arrives. A customer can wait until morning. Decide whether a daily comparison is enough. Write an architecture decision record, or ADR, so another team can challenge the choice.
### Diagram
Saved order → Find missing confirmation → Retry with same ID → One confirmation
### Principle
A block needs information and produces a result. Reconciliation compares expected and actual records. An idempotent receiver recognises a repeated request and avoids a second effect. Each solves a different problem.
### Configure
In Build a solution choose Orders. Set the key to order ID plus confirmation type. Name the support team as owner of exceptions. Remove the outbox, a delivery record saved with the order. Try reconciliation and the duplicate guard. Check the input each block needs with python3 tools/workbench.py blocks.
### Prompt
Use $workbench-compose for order confirmations due by 08:00. Compare a manual check, a daily comparison and an outbox. State the latest safe start time if recovery takes 30 minutes. Include the owner and a reason to change the decision.
### Try
python3 tools/workbench.py compose orders PAT-003 PAT-002
### Check
The comparison needs both lists and a way to retry. If either is missing, keep the gap open. A 07:45 start misses the deadline in the worst case. Even 07:30 leaves no margin. Test the chosen schedule before promising it.
### Explain
Transfer the design to Returns. Replace the outbox with reconciliation. With a five-minute limit and two minutes to process the batch, when must the scan start? Try ten minutes instead. Explain why an extra minute of waiting would now break the promise. Use the return ID so two returns on one order stay separate.

## distributed-process-review
### Title
Find the last safe handoff
### Purpose
Two workers see request R-17. One asks for two boxes and the other asks for five. Find where the work becomes permanent and who can resolve a disagreement.
### Diagram
Two requests → One unique key → Compare quantities → Reuse or hold
### Principle
A check and a later write leave time for a second worker to act. Make the database enforce the key during the write. On a repeat, compare the business values before returning the saved result.
### Configure
In Two workers choose different quantities. Compare the early read, unique key and guarded write. Mark each local commit, the point where a save becomes permanent. List timeouts before and after it, repeats, late messages and a service that stays down.
### Prompt
Use $distributed-process-review for R-17. Build a table with trigger, symptom, business effect, recovery and owner. Compare manual review with a guarded write. Include a lost reply and a changed quantity.
### Try
python3 tools/workbench.py demo race --json
### Check
The guarded run should keep one task. Equal quantities can reuse it. Different quantities need a conflict decision. Either worker may win. In Reservations, try a cancelled order instead. Ask the reviewer to compare what the caller knows with the saved refund after the reply disappears. For an external shipment, ask the carrier for proof before retrying a timed-out booking.
### Explain
Why can a unique key still hide an error? It limits the number of rows. A second request for five boxes may still get the answer for two. The warehouse lead needs both values.

## architecture-model-review
### Title
Fifteen arrows and one dangerous word
### Purpose
It is Friday afternoon. A colleague moves your order process into a new tool. All 15 arrows are there. The bank has sent payment advice, but Finance cannot match it to an invoice. Would you sign off the new model? Predict where “No” must lead before you lift the lid.
### Diagram
Cleared? → No → Investigate payment → Finance owns the exception
### Principle
Read the process like a sentence. A box names the action. An arrow says where to go. A label tells you when. A lane tells you who acts. Change one word and an unpaid invoice can look paid. BPMN describes the decision. C4 shows the software handoff. ArchiMate links the role to the supporting service.
### Configure
Open Model lab. Download order-to-cash.bpmn and open it in a BPMN modeler. Change the Yes and No labels at Cleared? in a practice copy. Save the file and use Check your own BPMN export. You can also try Swap Yes and No in the browser. For all three tools, double-click Run Model Import.command on the Mac.
### Prompt
Use $architecture-model-review. Compare our model pack with the exports. Start with the unpaid invoice. Ask me to predict the owner and outcome. Then trace f-14, rel-39, rel-40 and the Finance-to-ERP link. Separate presentation changes from changes that could alter a business decision.
### Try
python3 tools/import_review.py
### Check
The practice copy should flag f-13 and f-14. Restore the real export. Follow f-14 to b-investigate and f-15 to b-exception. In Archi, rel-39 assigns Finance and rel-40 connects the finance service. In Structurizr, Finance uses ERP. Now test a rejected order. Its handover belongs to Sales.
### Explain
A reviewer says, “Both processes have the same three endings.” Ask them which ending a failed match reaches. Only b-cash means paid. The other endings hand work to Sales or Finance. In your project, choose one expensive mistake and test the exact route that prevents it.

## workbench-demo
### Title
Show how a reading disappears
### Purpose
A sensor reports 21.5 °C. The bridge receives it and says “done”. The dashboard stays empty. Give your audience a chance to predict the Kafka record count before you open the trace.
### Diagram
HiveMQ delivery → Python bridge → Kafka history → SQLite row
### Principle
An acknowledgement is a reply about one step. Follow the same event ID across every handoff. A second message called control-43 shows that the later path works. It cannot prove that evt-42 arrived.
### Configure
Open Sensor lab. Start with the normal bridge run. Choose Early acknowledgement and then Retry. Switch to each broker for a separate test. Use the EMS tab to prepare an experiment. Only the other three products have recorded results.
### Prompt
Use $workbench-demo to rehearse a three-minute sensor lesson for an operations lead. Pause before Kafka. Ask how many events and rows survive each failure. Name the owner of the next check.
### Try
python3 tools/workbench.py demo sensors --json
### Check
Read the bridge arrays. Early acknowledgement leaves zero readings in Kafka. Withholding the reply after forwarding gives two readings in Kafka and one saved row. Exclude control-43 from both counts. Use Defend a decision to practise a fresh case before viewing sample answers.
### Explain
Why can a retry help and hurt? It gives unfinished work another chance. If the first write succeeded, the next worker must recognise the same event. Ask what happens if the value changes.

## workbench-grow
### Title
Turn a question into one tested improvement
### Purpose
A learner asks whether the EMS queue behaves the same way. A new experiment needs a clear finish line. Use the factory to record what is known, what is missing and who can check it.
### Diagram
Question → One backlog item → Focused test → Full cycle → Evidence
### Principle
An observation earns a stronger claim only within its tested scope. A plan describes what to measure. Test output records what happened. Keep the two separate.
### Configure
Read BACKLOG.md and .workbench/next.md after a cycle. Pick one ID or use the highest ranked feasible item. Specify the owner, synthetic input, expected result and stop condition. Ask for a brief if you only need a plan.
### Prompt
Use $workbench-grow for WB-115. Prepare a brief only. Name the EMS version and access evidence we still need, a test for a missing reply and the exact fields to capture. Stop before execution.
### Try
python3 tools/workbench.py next
### Check
For an implementation, run its focused test and then python3 tools/workbench.py cycle. Check catalog links and the rebuilt lesson. Move a completed item to CHANGELOG.md only with evidence. A missing licensed server leaves WB-115 open.
### Explain
Why does a green cycle leave a question open? It checks the saved evidence and local examples. It cannot prove how an untested broker behaves or whether a learner can defend a decision independently.

## sensor-lab
### Title
Investigate the missing minute
### Purpose
At 09:42 a greenhouse sensor reports 21.5 °C. At 09:43 the dashboard has a gap. The device team has a receipt and the database team has an empty result. Both teams may be right. You have five minutes to find the last copy.
### Diagram
Find evt-42 → Check the bridge → Read Kafka positions → Count saved rows
### Principle
Track one event through each handoff. A receipt answers one question about one step. A later message travelling through the same route tells you the system recovered. It says little about the missing minute.
### Configure
On an Apple silicon Mac, open Run Sensor Lab.command at the repository root. The launcher uses Homebrew and uv. It installs isolated runtimes, starts three brokers, runs 18 checks and stops the servers. Open the dated report. Keep the original evidence for comparison.
### Prompt
Use $sensor-lab to run a fresh local experiment. Ask for my prediction first. Show the last copy of evt-42 in the early case. Then ask me why a retry gives two Kafka positions and one saved row. Let me explain before you give the answer.
### Try
python3 tools/workbench.py demo sensors --json
### Check
This command shows the reference run. Compare it with bridge.json in the dated folder from your launcher. Remove control-43 from the count. Find one MQTT delivery and zero Kafka readings in early. Then find two different Kafka positions in lost.
### Explain
Would replaying Kafka repair the missing minute? Only if Kafka received the reading and still holds it. Otherwise ask the device team for a saved copy. If none exists, flag the gap. Never invent a temperature.

## observability-review
### Title
Decide what a missing result proves
### Purpose
Two agent sessions reuse one tool call ID. One result has no session. Decide whether both calls finished and who can check the receiving system.
### Diagram
Observe the hook → Match the session → Check the receiver → Decide on a retry
### Principle
A matching pair reports two observations. An unlinked result cannot safely be assigned by timestamp alone. A missing result does not prove the business action failed.
### Configure
Use the synthetic hook demo from the repository root. Ask for a prediction before revealing the four observations. Name an owner who could check a real receiver by business key.
### Prompt
Use $observability-review to inspect the four synthetic hook observations. Ask me which calls can be paired, then show what remains unknown. Explain what I would check before retrying.
### Try
python3 tools/workbench.py obs hook-demo
### Check
Expect one paired call, one incomplete call and one unlinked event. The pair is not proof of success. In MCP timeout, compare the caller, server and ledger before choosing a retry.
### Explain
Why can a missing result be unsafe to retry? The receiver may have saved the effect before its reply was lost. Check the business record and duplicate-handling contract or escalate.
