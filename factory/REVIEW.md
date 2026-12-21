# Project review · From a reading list to a working session

**20 December 2026 · Local review of the checkout before the workshop build**

The strongest part of this project was already working. A small experiment
made a real design problem easy to see. The weakest point came just after
the experiment. How could a learner choose another design, defend it and
show the result to someone else?

## What I found

The starting catalog contained 12 entries, including the local messaging
comparison. There was one runnable lab, two patterns, two review skills
and 15 passing tests. The catalog and model checks passed locally.

| Starting point | Why it matters | Change in this build |
|---|---|---|
| The order lab shows one confirmation after two delivery attempts. | A concrete number makes a good teaching moment. | Reuse the original simulation and reveal its results after a prediction. |
| Each pattern was a separate page. | A reader could combine patterns without checking their inputs. | Give four blocks explicit needs, results, costs and checks. |
| One working example covered repeated delivery. | It could suggest that a duplicate check can also find missing work. | Add a warehouse example. P2 never arrived, so a duplicate check never sees it. |
| The roadmap mixed delivered work with open questions. | An assistant could repeat an old task or report a draft as complete. | Keep open questions in one backlog with owner roles and acceptance tests. |
| Both skills reviewed existing designs. | There was no guided path from a first lesson to a demo. | Add skills for learning, building, presenting and improving. |
| The messaging project describes product choices. | A comparison cannot show how a specific broker behaves during an outage. | Keep its evidence level and plan a versioned experiment in WB-105. |

## Three problems I reproduced

1. In temporary model copies, switching the payment success and exception
   labels still passed. Removing every C4 relationship also passed.
   [Two regression tests](../tests/test_models.py) now protect the success
   outcome and essential handoffs. The checker still covers selected rules.
2. Mermaid 11.17.0 rejected the payment diagram at the node named
   `end`. Renaming the node to `cleared` fixed parsing. This checks the
   explanatory diagram. [WB-106](../labs/model-import/README.md) later checked the external imports.
3. The new messaging file was outside the Git index at review time.
   Copying only tracked files with the changed catalog broke validation.
   The build needs the complete set of source files. A clean checkout in CI
   is a useful final check before a release.

## Where to invest next

**First, close the gap between detection and action.** The pickup register
shows who owns a dispute. It cannot yet stop a shipment. WB-102 asks for
a release rule and a test. In the order case, WB-101 now shows when to alert
an operator. Its clock can reset. WB-114 takes that further.

**Then challenge the examples.** Try two writers, an unseen learner task
and a broker outage. Each can change a design decision. A longer list of
products would give us less evidence at this stage.

**Keep the learning test small.** Ask a learner to predict a result, run
the case, remove one block and defend a different option. Record which
step needed a hint. A successful build says the software worked. We have
no independent results for learning, presentation quality or adoption yet.

Read the [manifesto](../MANIFESTO.md), [factory decision](DECISION.md) and
[prioritised backlog](../BACKLOG.md).

## Local verification after the build

On 20 December 2026, the catalog check covered 20 entries. The cycle passed
34 tests across the order, pickup, model and workshop suites. Separate copies
of the local source files produced the same offline HTML with Python 3.11,
3.12 and 3.15. A vote for WB-103 moved it ahead of WB-102 in each temporary
copy. The shared backlog stayed unchanged.

An offline Chrome check used widths of 320, 390 and 1,340 pixels. It stepped
through both cases, opened the delay example and compared all 32 downloaded
decisions with the generated plans. These are interface checks. Only the two
reference designs have matching lab runs. The six skill files passed the
skill format check. All six Mermaid diagrams parsed with Mermaid 11.17.0.

To repeat the main check, run `python3 tools/workbench.py cycle`. For a
short presentation check, open the generated file without network access.
Try **Back** and **Restart**, reveal the results and compare them with the
JSON files. Remove each required block in turn. Check that a gap appears.
Save one alternative and check that the draft calls for a separate test.

The browser and Mermaid checks used temporary tools outside the normal
build. Remote CI, broker behaviour, external model imports and learner
outcomes were outside this local verification.
