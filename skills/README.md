# Fourteen ways to work with an assistant

Read the [fourteen illustrated Skill Bytes](BYTES.md) or open **Skill Bytes** in the workshop.

If you have a symptom in mind, start with the
[Decision inventory](../decision-playbooks/decision-inventory.md). Search for
`lost reply` and check which record matters. **Open $observability-review**
takes you to the lesson for the credit tool. **Skill prompt and sources**
gives you a case-specific prompt to use in a project session.

Start with the decision you face. You can copy a request into a project
session, or open a skill file and follow the steps yourself. The fourteen files
live here. The links under `.agents/skills/` point to the same files for
project discovery. If a session does not list a skill, ask the assistant to
read its linked file directly.

| I want to… | Try this prompt | Useful result |
|---|---|---|
| Choose a host | [Review hosting](hosting-review/SKILL.md) — “Use $hosting-review to test a lost save and a stale edit before comparing first-year costs.” | A deployment choice, a restore check and assumptions to challenge |
| Check an alert | [Review alerts](alert-review/SKILL.md) — “Use $alert-review to test a five-minute deadline when the monitor restarts at four.” | A clock choice, one incident key and a safe operator action |
| Decide who can act | [Review access](access-policy-review/SKILL.md) — “Use $access-policy-review to show who may release this order. Change the site and repeat the check.” | A trust diagram, a permission table and a check on the saved effect |
| Recover missing records | [Review a replay](event-replay-review/SKILL.md) — “Use $event-replay-review to compare missing approvals with unreadable events. Test my cutoff.” | A repair list, a hold list and a repeat check |
| Plan an API change | [Review an API](api-contract-review/SKILL.md) — “Use $api-contract-review to test both rollout directions and a queued retry.” | A compatibility table and a rollback decision |
| Set a retry limit | [Review retries](retry-review/SKILL.md) — “Use $retry-review to compare a temporary outage with a lost reply. Give me a deadline to defend.” | A stop rule, a test and an owner for pending work |
| Explain missing telemetry | [Review observability](observability-review/SKILL.md) — “Use $observability-review to compare these synthetic hook observations and identify the next safe check.” | An evidence map, unknowns and a safe handoff |
| Investigate | [Sensor lab](sensor-lab/SKILL.md) — “Use $sensor-lab to run the missing minute case and challenge my explanation.” | A fresh trace and a recovery decision |
| Learn | [Guide](workbench-guide/SKILL.md) — “Use $workbench-guide to teach me why a duplicate check cannot find a missing pickup.” | A prediction, a simple diagram and an answer |
| Design | [Compose](workbench-compose/SKILL.md) — “Use $workbench-compose to compare two ways to record [return credits](../labs/return-deadline/README.md). Give us five minutes, then ten.” | Two options, a latest start time and a decision with a test |
| Check a process | [Process review](distributed-process-review/SKILL.md) — “Use $distributed-process-review to find where the order can be saved twice.” | A failure table with owners |
| Check the models | [Model review](architecture-model-review/SKILL.md) — “Use $architecture-model-review to trace a disputed payment across the three views.” | A map of responsibilities and missing links |
| Present | [Demo](workbench-demo/SKILL.md) — “Use $workbench-demo to rehearse the pickup case with a warehouse manager.” | A short script with measured results |
| Improve | [Growth](workbench-grow/SKILL.md) — “Use $workbench-grow to implement one local backlog item, test it and stop.” | One reviewable change and the next question |

## Practise a recovery review

Open [Reservations](../labs/reservation-recovery/README.md). Try “Use
$distributed-process-review to walk me through R-17. Pause when the refund
reply disappears. Ask for my evidence before you show the ledger. Then
change one assumption and allow partial refunds.” A useful answer names
the original charge, the reversal key and the person responsible for any gap.

## Try a handover

Learn why P2 disappeared. Ask the composer for a design and give it to the
process reviewer. Ask the presenter to show the weakest point. Give the growth
skill one unanswered question. One good test of the handover is whether each
step keeps P3 open until a person has checked the conflict.

These are proposed instructions. A valid file and a passing lab do not tell
us how well an assistant will teach. See [the WB-104 exercise](../exercises/decision-defence/README.md).
