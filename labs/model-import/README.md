# LAB-005 · Fifteen arrows and one dangerous word

The bank sent payment advice. Finance cannot match it to the invoice. Someone
just moved the process into a new tool. The diagram opens, all 15 arrows
are visible and a colleague wants to approve the change. What should you check
before you agree?

**Make a prediction.** At “Cleared?”, follow No. Write down the next action,
the final event and the team that owns the work. Then check the actual export.

```text
Accepted? ── No ──→ Review held order ──→ Hold handed over · Sales
    Yes
     ↓
Ship → Invoice → Payment advice → Match → Cleared?
                                            ├ Yes → Cash cleared · Finance
                                            └ No  → Investigate → Exception handed over · Finance
```

## Run the experiment

On Apple silicon with Python 3.10+, Node.js, npm and Google Chrome, double-click
[Run Model Import.command](../../Run%20Model%20Import.command) or run the first
command below at the project root. The launcher downloads checked archives
for a local Java runtime, Archi and Structurizr. It reuses the sensor lab JDK
when available. npm installs locked dependencies in .workbench/model-kit.
It needs internet access for installation. The models stay local.

```sh
./Run\ Model\ Import.command --no-open
open .workbench/my-models.html
```

The dated directory printed by the launcher contains the three exports,
the native orders.archimate file, an Archi HTML report, screenshots,
structurizr.log, archi.log and bpmn.json. Each run gets its own directory.
If a run fails, inspect those files. The latest successful page may be older.
The launcher stops on comparison failures. Keep the previous inputs intact.

For an offline demonstration, use the saved [evidence](evidence/).

```sh
python3 -B tools/import_review.py
python3 -B tools/workbench.py cycle
open .workbench/models.html
```

The cycle checks saved exports. Only the launcher starts the three tools.
The source files and stable IDs live in the [model pack](../../reference-architectures/order-to-cash/README.md).

## Give a three-minute demo

1. **Predict.** “Does a message from the bank mean the invoice is paid?” Pause.
   In Model lab choose **Swap Yes and No**. Look at the red route. An unpaid
   invoice now reaches Cash cleared. This is a deliberate edit in memory.
2. **Prove it.** Choose **Check real export**. Zoom into the lower right of
   the [reopened BPMN](evidence/process.png). The No arrow f-14 leads to
   b-investigate. Flow f-15 ends at b-exception. Only f-13 reaches b-cash.
   The Sales handover b-hold ends a different path. All three end events
   survived with their lane owners.
3. **Find the owner.** Switch to ArchiMate. Select Finance Operations support.
   Read rel-39 from Finance to Investigate payment and rel-40 from Finance
   processing to that activity. The C4 table shows Finance using ERP.
   Ask who owns a failed match. The bank supplies evidence. Finance investigates.

**Why does the table show more links after import?** Structurizr infers three
system-level links from container relationships. The portal can communicate
with ERP because its integration worker does. A new link can describe the
same interaction at a different level.

## Open the files yourself

### BPMN · bpmn-js 18.33.1 in Chrome 159.0.8154.108

Download order-to-cash.bpmn in Model lab. Open it in a BPMN editor, save a copy,
and reopen it. In **Check your own BPMN export**, choose the copy. The browser
compares flow IDs, source, target and label locally. Change both exit labels
in a second copy and try again. Expect f-13 and f-14. If the tool generates
new IDs, investigate the mapping before accepting it.

The [local modeler script](bpmn.cjs) uses [bpmn-js](https://github.com/bpmn-io/bpmn-js)
to import XML, save XML and reopen the result. It recorded [zero warnings](evidence/bpmn.json).
All 15 flows were registered. The three lanes and end events are readable
at full size. The [export](evidence/export.bpmn) reordered diagram items and
shortened coordinates such as 165.0 to 165. The checker compares numeric values
and matches named siblings by ID. It preserves waypoint order.

### ArchiMate · Archi 5.12.1

Use the Open Exchange XML import in [Archi](https://www.archimatetool.com/download/).
Select order-to-cash.archimate.xml. Open the five views, then export in Open
Exchange XML again. The launcher also saves a native copy that you can open
directly. See the [Archi command line](https://github.com/archimatetool/archi/wiki/Archi-Command-Line-Interface)
and the exact arguments in [run.py](run.py).

Archi validated the import and export. The [returned XML](evidence/export.xml)
kept 31 elements, 43 typed relationships, 49 diagram nodes and 48 connections
across five views. A relationship can appear in several views. Archi added
97 styles and schema metadata and reordered connections. The comparison
ignores these style records and checks the view membership, coordinates,
IDs, endpoints, names and types. In the [Sales](evidence/view-lane-sales.png)
and [Finance](evidence/view-lane-finance.png) pictures several lines cross.
Follow IDs when the lines are confusing. The warehouse and technology views
are easier to read. Enlarge the wide decomposition view to read the labels.

### C4 · Structurizr CLI 2025.11.09 with DSL 5.0.2

From the project root, after setup, use the [Structurizr CLI](https://github.com/structurizr/cli/releases/tag/v2025.11.09)
with Java 21 on PATH. Write to a fresh folder.

```sh
output=$(mktemp -d)
bash .workbench/model-kit/cli/structurizr.sh export -workspace reference-architectures/order-to-cash/workspace.dsl -format json -output "$output"
```

Read [workspace.json](evidence/workspace.json). Find structurizr.dsl.identifier
for each original name. The 12 declarations and 11 explicit relationships
survived. Three implied relationships carry linkedRelationshipId. Check
Landscape, PortalContext and PortalContainers for their members and arrows.
The JSON and the derived table are readable. We did not measure visual C4
layout, compare every style or convert JSON back to DSL.

## Decide whether to accept

The solution architect owns this handover. Keep the source pack as the
reference. A screenshot is enough for a discussion. For editable reuse,
compare each export and ask the business owner to explain the high-cost
exception. Accept these tested versions for the synthetic workshop. Stop
on a missing owner, changed endpoint, changed decision or unclear ID mapping.
Repeat the test after upgrading a tool or changing the source.

For a manual comparison, copy the dated run directory, replace the relevant
export and run `python3 -B tools/import_review.py /path/to/copy`. The browser
registry and images still describe the original run. Rerun the launcher for
fresh evidence from all tools. Run the [negative tests](../../tests/test_import_review.py)
with `python3 -B -m unittest discover -s tests -p test_import_review.py -v`.
They cover swapped labels, a redirected ArchiMate relationship and a removed C4 link.

The comparison is deliberately strict about IDs. It cannot prove formal
notation compliance, automatic payment execution or a human reviewer’s judgement.
