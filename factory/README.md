# How the factory works

After a cycle, open .workbench/skills.html for [Skill Bytes](../skills/BYTES.md) or .workbench/sensors.html for the [recorded sensor lab](../labs/sensor-handoff/README.md).

A useful question enters the Workbench. A small, tested example comes out.
The next question comes from the part we still cannot explain.

```mermaid
flowchart LR
    question[Business question] --> match[Find related examples]
    match --> choice[Choose blocks]
    choice --> experiment[Run a failure test]
    experiment --> explain[Show the decision]
    explain --> gap[Record a gap]
    gap --> queue[Rank the next task]
    queue --> question
```

## What happens automatically

Run `python3 tools/workbench.py cycle` from the repository root. The same
command runs in CI on pushes and pull requests. It checks the catalog, models
and tests. It then runs the SQLite labs in temporary databases,
checks the available block choices and writes the following local files.

| Output under `.workbench/` | How to use it |
|---|---|
| `models.html` | Inspect the saved model imports and test a changed payment branch. |
| `skills.html` | Read fourteen lessons and choose an exercise from the section map. |
| `hosting.html` and `hosting.json` | Test a lost save, change the sharing requirement and compare first-year estimates. |
| `alerts.html` and `alerts.json` | Compare three clocks after a process restart. Check the saved incident and move through the timeline. |
| `access.html` and `access.json` | Choose a caller, action and order. Predict the decision and inspect the saved state. |
| `replay.html` and `replay.json` | Compare business events with captured row changes and choose which pickup to restore. |
| `contracts.html` and `contracts.json` | Test old and updated tills against three order contracts and trace a repeated order. |
| `reservations.html` and `reservations.json` | Compare manual recovery with a saga and check the refund after a lost reply. |
| `retries.html` and `retries.json` | Predict a retry policy and inspect the virtual clock for four incidents. |
| `sensors.html` | Replay the checked broker traces and open the EMS test plan. |
| `defence.html` and `examples.html` | Start an unaided exercise or present a separate scored example. |
| `race-demo.html` and `race.json` | Compare two concurrent workers and inspect the recorded outcomes. |
| `pickup-demo.html` | Replay WB-102 and compare four messaging options. |
| `returns.html` | Compare two credit times and change the deadline in the builder. |
| `credits.html` and `credits.json` | Replay two [MCP timeouts](../labs/ai-observability/README.md#did-the-timed-out-tool-already-save-the-credit) and check the ledger before retrying. |
| `usage.html` and `usage.json` | Predict a fictional model price and explain an unknown total. |
| `observability.html` and `observability.json` | Compare separate synthetic MCP, cost and diagnosis evidence; see which production measures remain unknown. |
| `observability-local.html` | Created separately by `obs dashboard`: a private, dated aggregate snapshot plus the synthetic overview. The cycle does not refresh it. |
| `workbench-embed.html` | Embed the workshop inside a page that already has navigation. |
| `index.html` | Search the [decision inventory](../decision-playbooks/decision-inventory.md), open a demo and save a draft with the check for your choice. |
| `orders.json`, `pickups.json` and `returns.json` | Inspect the observations behind each table. |
| `orders.md`, `pickups.md` and `returns.md` | Review the reference decisions before a meeting. |
| `questions.md` | See what fails when one block is removed. Try a different chain that fits the inputs. |
| `next.md` | Give one ranked task, its owner role and its acceptance check to a contributor. |

A failed check stops the build. An older output folder may still be present.
Each successful build replaces generated files. Save your own drafts elsewhere.
Local votes survive a rebuild. CI uses the shared backlog without local votes.

## Check the decision inventory

Keep the symptom, two alternatives and their acceptance checks together
in [inventory.json](inventory.json). Use IDs from the catalog. The
[inventory code](../tools/inventory.py) reads observations from the same
data as the demos. A route can be a plan even if its parent lab has run.
Keep that distinction visible in the search result and exported draft.
The builder links use the block IDs from [cases.json](cases.json).

Keep the short symptom terms specific. The build indexes the displayed
questions, option names, owner roles and skills automatically. The terminal
and offline page use the same words to find an exact phrase first, then
rank partial matches. If you change the ranking, run both checks below.
Try a long question, a short symptom and a case outside the selected area.

Run `python3 -m unittest discover -s tests -p test_inventory.py -v` before
the full cycle. To check the generated page on a Mac with Chrome and the
[model lab](../labs/model-import/README.md) dependencies installed, run

```sh
NODE_PATH="$PWD/.workbench/model-kit/node_modules" node tests/check_inventory.cjs .workbench
```

For WebKit or Firefox, append `webkit` or `firefox` if the matching Playwright
browser is installed. The optional check works offline at 320, 375 and 1280
pixels. It opens each demo or plan, checks the proposed skill, tries both
options and reads the downloaded Markdown. The regular cycle needs no browser.

## How a question becomes a change

For a technology practice task, start with a synthetic problem and compare
alternatives, licensing, resource needs and maintainability. Build an
isolated demo with start, stop and cleanup instructions. Record the actual
tool versions, results and blocked checks. Ask a learner to operate and
explain it independently; a generated artifact is not evidence of mastery.

1. **Listen.** Suppose someone asks, “Can we release the disputed pickup?”
   Search `python3 tools/workbench.py find pickup` and read the matching card.
   Compare the question with [open work](../BACKLOG.md).
2. **Choose.** Run `python3 tools/workbench.py next`. To give an existing
   question one local vote, run `python3 tools/workbench.py vote WB-115`.
   The command appends only its ID to `.workbench/votes.txt`. Remove the
   last matching line to undo it. Priority comes first, then votes, then
   file order. A closed ID no longer counts. Votes measure local preference.
3. **Build one change.** In a project session, ask “Use $workbench-grow to
   implement the next feasible local item. Show the failing example, test
   the change and stop after one item.” You can name an ID instead. The
   [skill](../skills/workbench-grow/SKILL.md) follows the acceptance check.
4. **Review the difference.** Run the small test first, then the cycle.
   Try explaining the change in two minutes. Keep the task open if a claim
   still needs evidence. Once complete, move the ID and evidence into
   [the change log](../CHANGELOG.md). Run the cycle again for the next brief.

The command generates exercises and ranks work. A contributor or an assistant
starts each source change. Nothing runs in the background, edits the backlog
by itself, publishes a release or changes an external system.

## A complete example

WB-101 asked who notices a stuck confirmation. The first check had no monitor
to run. The new [delay demo](../labs/order-confirmation/README.md) observes
two orders. It opens one alert at minute five and clears it at minute seven.
A repeat leaves two recorded confirmations for two orders. The tests pass.

The original watch forgets its first observation after a restart.
[WB-114](../labs/order-confirmation/ALERTS.md) compared two durable clocks.
Both restored the alert at minute five. Delaying the first scan to minute
three separated their results. The clock chosen by the order owner now
matters even when the monitor recovers perfectly.

## Add a new question

Use the next unused ID across the backlog and change log. Copy this structure
into [BACKLOG.md](../BACKLOG.md) at the right priority. Keep the second-level
heading and both bold labels. The command reads them directly.

```markdown
## WB-200 · P1 · What happens if a return arrives twice?

**Owner** — Returns lead. **Start** — [Existing block](patterns/idempotent-consumer.md).

Compare one return ID with two separate returns for the same order.

**Done when** a repeat has one effect, two valid returns stay separate
and a conflicting value is visible to the returns lead.
```

## Add a block or case

Start with [catalog.json](../catalog.json). Reuse a card if it already
answers the question. Give a new problem one file and a stable ID. Keep
evidence levels honest. A proposed idea has a reason. A source-informed
claim has a source. A demonstration has a runnable example. A tested lab
has a command, an observed result and an explicit limit.

Each selectable pattern has a `block` object. Its `needs` must already exist
in the case or come from another block. Its `gives` become available to the
next block. The builder resolves dependencies regardless of selection order.
It also shows blocked choices and missing goals. The
[returns case](../labs/return-deadline/README.md) adds a clock for a
single batch. It compares the first available start plus processing
time with an inclusive deadline. The builder cannot estimate capacity,
predict queue delays or prove that two products work together.

For a new exercise copy a case in [cases.json](cases.json). Choose available
inputs, goals, a small list of up to six options and the exact blocks used in
the lab. Add a local runner in [workshop.py](../tools/workshop.py), reference
it in `DEMOS`, and include its tests in [the cycle](../tools/workbench.py).
Verify the link between the lab and the proposed blocks in
[test_workshop.py](../tests/test_workshop.py). Check the replay on a narrow
screen and try a wrong choice. Each case gets its own raw observations.

Use synthetic data only. Keep primary sources and version limits next to the
claim. See the [decision behind the factory](DECISION.md) for trade-offs.

## Prepare the main site integration

The build creates a self-contained `.workbench/workbench-embed.html` with
local controls and no global header. Copy this file into a future site build
as a static asset. A sample parent page can use the following markup.

```html
<iframe src="./workbench-embed.html" title="Architecture Workbench"
        width="100%" height="960" style="border:0"></iframe>
```

The frame keeps the workshop styles separate from the page. It includes the
Latin variable fonts Inter and Source Serif 4 from Fontsource with their OFL
licences. The standalone version uses the [main site mark](https://dkharlanau.github.io/assets/img/logo-d.svg).
Compare the colours with the [site tokens](https://dkharlanau.github.io/assets/css/tokens.css)
when refreshing the design. Check the final site path, frame height and
content policy before publication. The local build never publishes.
