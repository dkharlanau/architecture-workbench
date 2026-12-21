# One Order-to-Cash process, three architecture models

The interesting part of architecture modelling is not drawing a beautiful
diagram. It is deciding what needs to remain visible when the audience changes.

Imagine a distributor selling goods to business customers through a portal.
Sales checks incoming orders, the ERP owns the sales and accounting records,
the warehouse manages physical fulfilment, and finance matches incoming
payment advice. A customer expects an order and an invoice; the enterprise
expects cash or a controlled exception.

This is a **synthetic** design, not a representation of any real customer or
a verified SAP implementation. ERP could be SAP S/4HANA, but its release-specific
interfaces, credit checks, delivery and financial configuration are decisions
outside this example.

## Use the files

| Question | Model | Editable source | Tool |
|---|---|---|---|
| Who interacts with the portal and how is it built? | C4 | [workspace.dsl](workspace.dsl) | [Structurizr](https://docs.structurizr.com/) |
| How does work flow, and who owns exceptions? | BPMN | [order-to-cash.bpmn](order-to-cash.bpmn) | [bpmn.io demo](https://demo.bpmn.io/) or a BPMN modeller |
| What business activities depend on which application services and infrastructure? | ArchiMate | [order-to-cash.archimate.xml](order-to-cash.archimate.xml) | [Archi](https://www.archimatetool.com/) — import Open Exchange XML |
| Where do the models disagree? | Traceability | [traceability.json](traceability.json) | Python checker |

The BPMN and ArchiMate files use their respective exchange namespaces and
include layout information. The C4 workspace declares landscape, context and
container views. **Both XML files passed XSD validation using upstream schema copies, and the
local cross-view checks passed.** [WB-106](../../labs/model-import/README.md)
verified a Structurizr parse and BPMN and ArchiMate imports. Full notation
conformance remains outside these checks. See the
[validation record](VALIDATION.md). The small Mermaid diagrams
below explain the intent, not the official graphical notation.

## View 1 — C4: software boundaries and ownership

```mermaid
flowchart LR
    customer[Customer] -->|Submit order| portal
    sales[Sales operator] -->|Review exception| portal
    subgraph portal[Order portal system]
        ui[Web UI] -->|HTTPS JSON| api[Order API]
        api -->|SQL| db[(Portal DB)]
        relay[Integration worker] -->|SQL| db
    end
    relay -->|Approved interface| erp[ERP]
    erp -->|Fulfilment request| wms[Warehouse system]
    wms -->|Shipment confirmation| erp
    bank[Bank feed] -->|Payment advice| erp
    finance[Finance operator] -->|Reconcile payment| erp
```

The portal database stores order-intake state and outbound intent. The ERP
remains the authoritative source of sales orders, billing documents and
accounting/clearing state. The warehouse owns physical execution records.
The bank feed supplies payment evidence, not clearing decisions.

A **C4 container** is an application or data store; it is not necessarily a
Docker container. The portal's UI, API, relay and database are its containers.
ERP and WMS are external software systems. The portal context view shows only
its direct neighbours; the landscape view shows the broader chain.

The diagram deliberately does not specify which SAP API or IDoc to use.
The system owners must verify interface availability, transactional
guarantees, data ownership and error handling in the actual landscape.

## View 2 — BPMN: behaviour and exception ownership

```mermaid
flowchart TD
    start([Order received]) --> intake[Capture order]
    intake --> validate[Validate order]
    validate --> ok{Accepted?}
    ok -->|No| reject[Review held order] --> hold([Hold handed over])
    ok -->|Yes| create[Create sales order]
    create --> release[Release fulfilment]
    release --> ship[Confirm shipment]
    ship --> invoice[Issue invoice]
    invoice --> advice((Payment advice received))
    advice --> clear[Match and clear payment]
    clear --> paid{Cleared?}
    paid -->|Yes| cleared([Cash cleared])
    paid -->|No| investigate[Investigate payment] --> exception([Exception handed over])
```

The formal BPMN model contains one company process with Sales Operations,
Warehouse Operations and Finance Operations lanes. Customers and the bank
are external parties; the payment advice is represented by a message catch
event, not a sequence flow across an enterprise boundary. A separate
collaboration diagram would be needed to model their independent behaviour.

The process instance can end in one of three states: cash cleared; a held
order handed over; or a payment exception handed over. The last two are
not successful Order-to-Cash completion. They require named exception
ownership, monitoring and a downstream resolution process.

The model excludes partial fulfilment, returns, split invoices, credit
memo handling and payment timers. This is not an executable BPMN workflow.

## View 3 — ArchiMate: impact of change

```mermaid
flowchart BT
    infra[Technology service: portal runtime] -->|serves| portal[Application component: portal]
    portal -->|assigned to| intake[Application function: capture and review]
    intake -->|realizes| service[Application service: order intake]
    service -->|serves| business[Business process: capture order]
    ERP[Application component: ERP] -->|assigned to| finance[Application function: billing and clearing]
    finance -->|realizes| fs[Application service: finance processing]
    fs -->|serves| invoice[Business process: issue invoice]
```

ArchiMate connects business behaviour to application functionality and
technology. The exchange model contains business roles, business subprocesses,
application components, functions and services, and the portal technology
layer. Assignment, realization, serving and composition relationships make
the chain explicit. These are distinct concepts: the service is what the
application exposes, while the component is a structural part of the system.

For example, retiring the portal runtime creates an impact path through the
portal component, intake function and service to capture/review work. It
does not automatically prove that the ERP must be replaced.

## Which diagram do I need?

| Situation | Start with | Add when needed |
|---|---|---|
| Clarify software scope and dependencies | C4 context | Container view for responsibility boundaries |
| Define who handles payment exceptions | BPMN | Decision table for matching rules |
| Assess application replacement | ArchiMate | C4 and interface contracts for technical redesign |
| Check whether an order can be lost after commit | BPMN + C4 | Sequence diagram and [failure lab](../../labs/order-confirmation/README.md) |
| Review operational or security controls | Deployment and trust-boundary model | [Order access](../../labs/order-access/README.md) checks one proposed release boundary. The rest of the landscape needs its own review. |

## Traceability is more important than three beautiful diagrams

Example: match payment (BPMN `b-match`) is supported by ERP (C4 `erp`),
with the business behaviour `am-match` served by `am-finance-service`.
Finance Operations owns the exception. For the payment message catch event,
the mapped service provider is the bank feed; the company-side receiver is
the ERP and Finance Operations owns follow-up. These references are maintained in the
traceability file because each representation addresses a different question.

Run from the repository root:

```bash
python tools/check_models.py
python -m unittest discover -s tests -v
```

The checker detects missing model elements, broken references, incorrect
lane assignments, unreachable business steps, missing outcome coverage and
inconsistent business-to-application traceability. It is a guardrail for
these files, not a general-purpose BPMN or ArchiMate validator.

## A 20-minute architect exercise

1. Assume a bank payment feed is replaced by a new provider. Which models
   need changes? Which business process remains unchanged?
2. Assume the ERP payment matching service accepts duplicates. Identify
   what additional constraints and tests should exist. Do not claim the
   diagrams prove idempotency.
3. Add a payment timeout branch and name an exception owner. Decide whether
   the resulting state is a handover or actual cash clearance.
4. Explain the design in two minutes: boundary, owner, main flow, exception,
   trade-off and a validation question.

A strong answer separates what the business needs from how one application
implements it. The models are a way to find omissions, not a substitute for
stakeholder decisions or system tests.

## References

- [C4 diagrams](https://c4model.com/diagrams), [context](https://c4model.com/diagrams/system-context), [container](https://c4model.com/diagrams/container)
- [Structurizr DSL container view](https://docs.structurizr.com/dsl/cookbook/container-view/)
- [OMG BPMN 2.0.2 and machine-readable schemas](https://www.omg.org/spec/BPMN/2.0.2/)
- [Open Group ArchiMate 101](https://archimate-community.pages.opengroup.org/workgroups/archimate-101/)
- [ArchiMate Model Exchange schema](https://github.com/archimatetool/archi/tree/master/org.opengroup.archimate.xmlexchange/xsd)
