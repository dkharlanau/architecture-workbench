# Which example can I use for this decision?

**GUIDE-002 · Local workshop · Owner role — Workbench maintainer**

Someone says, “The money adds up. Why are we still talking about refunds?”
Ask when the customer was promised a credit. That one detail can change
which solution you can defend.

## From a symptom to a draft

Open `.workbench/index.html`. On a fresh checkout, run
`python3 tools/workbench.py cycle` first. Search by what went wrong.
You can also paste a question you remember from a demo. Try **Whose five
minutes are we counting?** The alert case asks when the clock starts.
**Late refund** asks when the first credit landed. Both mention five
minutes, but the owner and the evidence differ.

A full title, prediction, follow-up question or skill name brings back
its matching cases. For fragments, the inventory favours whole words
over prefixes and gives extra weight to the terms chosen for each case.
With an area filter active, **Search all areas** keeps the question when
a match is elsewhere. Check the rule and the owner before using a design.
The search cannot judge whether it fits your situation.

| What you hear | Search for | What to put on screen |
|---|---|---|
| “The order is there. My inbox is empty.” | `no receipt` | [Orders](../labs/order-confirmation/README.md) shows what survives a crash. |
| “The picker says nine. I approved one.” | `release P3` | [Pickups](../labs/pickup-recovery/README.md) separates a repair from permission to release. |
| “The refund took too long.” | `late refund` | [Returns](../labs/return-deadline/README.md) compares the first saved times. |
| “The refund tool timed out.” | `MCP timeout` | [Two ledgers](../labs/ai-observability/README.md#did-the-timed-out-tool-already-save-the-credit) tell different stories after the same timeout. |
| “Can our queue recover this reading?” | `EMS` | The [five-case test plan](../labs/sensor-handoff/README.md#tibco-ems--wb-115--plan-only) still needs a licensed run. |

Prefer the terminal? Run `python3 tools/workbench.py find late refund`.
Use the suggested command or find the same card in the browser. On a
keyboard, press ↓ from search to browse or Enter to reach the current case.
A link such as `index.html#returns` identifies the case only. Save the
Markdown draft to keep a choice, deadline and reasoning beyond this tab.

## Give a two-minute demo

**Predict.** Two approved returns share order O7. One is €12 and one is €8.
Each path takes two minutes to write the batch. A relay starts at minute
one. The existing scan starts at eight. How many credits will the ledger
show after ten minutes? How many met a five-minute promise?

**Show.** Search for `late refund` and select **Open demo**. Walk through
the lost reply. Ask which ID the receiver needs to recognise on a retry.
Go back to **Decision inventory** and select **Reveal result**.

```text
Approval at 0        First saved credit times              Balance
  ├─ Relay at 1  →   R1 and R2 at 3    →   both on time      €20
  └─ Scan at 8   →   R1 and R2 at 10   →   both late         €20
```

**Change one fact.** Choose **Use the existing scan**, then **Test in builder**.
Move the deadline to ten minutes. Return to the inventory. The scan fits
exactly. Ask the returns lead whether zero time to spare is acceptable.
The deadline follows you back. Save any custom block combination in the
builder itself. The inventory keeps the named proposal you selected.

## A short decision record

**Proposed for this example.** The returns lead needs one local credit
per return ID within five minutes of approval. A write at minute five
counts. Check the platform’s existing credit queue first. If it can keep
the first write time and recognise a repeat, test it against the same clock.

The scan misses the five-minute target. A relay that can start at minute
one leaves two minutes to spare. It needs a saved intent, a receiver that
recognises repeats and someone to notice pending work. The local SQLite
exercise uses simulated minutes. Bank settlement and queue delays are unknown.

**Acceptance check.** Approve both returns, lose a reply and replay the
batch. Require two entries, two unchanged first write times and a visible
conflict if the amount changes. Reopen the choice if the team can wait
ten minutes, the queue starts later or the promise changes to settlement.

```sh
python3 tools/workbench.py demo returns
python3 tools/workbench.py compose returns PAT-003 PAT-002 --due 5
python3 tools/workbench.py compose returns PAT-003 PAT-002 --due 10
```

The first comparison exits with code 1 and reports a five-minute gap.
The second exits with code 0. Both interpret the same lab schedule.

## What earns trust here?

The source line names the kind of evidence behind the answer. A local run
comes from the workshop build. A recording comes from a separate run.
A simulated clock, a fictional price and a proposed skill each have a
narrow purpose. **Plan only** means there is no observation to show.

Expand **Skill prompt and sources** to inspect the command and copy a
question into a project session. The [skills](../skills/README.md) suggest
how to investigate. To practise without hints, try the
[decision defence](../exercises/decision-defence/README.md) on a separate case.
A passing lab cannot establish anyone’s proficiency.

## Why this inventory lives in the workshop

A file list would be easier to maintain, but the reader would still have
to connect the experiment, its limits and the right skill. A hosted search
service would add a deployment and a place where queries could be stored.
The local page uses the existing catalog and lab outputs. Search text and
draft notes stay in the tab. Copy and download are explicit actions.

The maintainer owns the [case descriptions](../factory/inventory.json).
A missing reference, broken option or stale result can mislead a presenter.
Check the [build and browser exercise](../factory/README.md#check-the-decision-inventory)
after changing a card. Revisit the search rules when real questions
repeatedly lead to the wrong case. There has been no timed learner trial.
