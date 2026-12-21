# Validation record

## 2026-12-20 · WB-106

[LAB-005](../../labs/model-import/README.md) adds Structurizr CLI 2025.11.09,
bpmn-js 18.33.1 and Archi 5.12.1 checks with returned files and rendered views.
The checks preserved all three outcomes, 15 BPMN flows, 43 ArchiMate
relationships and 11 explicit C4 links. Graphical C4 layout remains open.

## Earlier baseline

Date: 2026-12-16. Status: local checks completed; no production system involved.

| Check | Result | Scope |
|---|---|---|
| BPMN XML schema | Passed | BPMN20.xsd retrieved from bpmn-io/bpmn-moddle |
| ArchiMate XML schema | Passed | ArchiMate 3.1 Open Exchange Diagram XSD retrieved from archimatetool/archi |
| Cross-view checker | Passed | 10 activity mappings, 3 outcomes, 4 software systems, 31 ArchiMate elements, 43 relationships |
| Positive + negative tests | Passed | 9 tests, including deleted mappings and broken/contradictory references |
| Structurizr DSL | Partial | Locally checked identifiers, relationships and view declarations; full DSL parser not run |
| External tool import and rendering | Not tested | Open the supplied files in appropriate modelling tools; visual rendering may vary |
| Production behaviour and SAP product-specific capabilities | Not tested | Synthetic model only |

Schema validation verifies structure and schema-defined constraints, not
all legal element/relationship combinations, runtime behaviour, or whether
every modelling tool will import and display the file exactly as intended.

## Reproduce

Run standard-library tests and the scoped checker without additional dependencies:

```sh
python tools/check_models.py
python -m unittest discover -s tests -v
```

Optional XSD validation uses lxml (install separately in an isolated environment).
The schema sets used are from these upstream repositories:

- [BPMN schema directory](https://github.com/bpmn-io/bpmn-moddle/tree/main/resources/bpmn/xsd):
  BPMN20.xsd, BPMNDI.xsd, Semantic.xsd, DI.xsd, DC.xsd.
- [ArchiMate schema directory](https://github.com/archimatetool/archi/tree/master/org.opengroup.archimate.xmlexchange/xsd):
  archimate3_Diagram.xsd, archimate3_View.xsd, archimate3_Model.xsd, xml.xsd.

Keep each schema set together in a local directory. Run:

```sh
python tools/validate_model_schemas.py \
  --bpmn-xsd /path/to/bpmn/BPMN20.xsd \
  --archimate-xsd /path/to/archimate/archimate3_Diagram.xsd
```

The script uses local XSD files, not downloads, and disables network access for
XML parsing. No third-party XSD files are distributed with this repository.
For a verified standard and machine-readable files, consult
[OMG BPMN 2.0.2](https://www.omg.org/spec/BPMN/2.0.2/). The ArchiMate schema
used reports version 3.1; this does not establish compliance with every
release of the ArchiMate language.
