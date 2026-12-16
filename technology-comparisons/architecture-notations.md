# C4, BPMN or ArchiMate?

**ID:** CMP-002 · **Maturity:** source-informed decision aid

Three useful ways to look at the same system, not three replacements for one
another. Choose a viewpoint by the decision and intended audience.

| Dimension | C4 | BPMN | ArchiMate |
|---|---|---|---|
| Primary question | How is software structured? | How does work progress? | Which enterprise capabilities and services depend on which assets? |
| Useful abstraction | Software system and containers | Events, activities, gateways and collaborations | Business, application and technology elements and relationships |
| Good first audience | Product team, engineering, support | Process owners, analysts | Enterprise and solution architecture stakeholders |
| Typical misuse | Component detail in a context view | Treat a lane as an external participant | Use a layered diagram with unlabeled generic links |
| Native starting file | Structurizr DSL | BPMN 2 XML | ArchiMate Open Exchange XML |
| Limitation | Static diagrams do not describe business exception lifecycle | A process map does not define software ownership or deployment | A portfolio model does not prove runtime behaviour |

For a warehouse integration, first use BPMN to agree where fulfilment ends and
exceptions transfer. Then use C4 to expose software responsibilities and data
ownership. Use ArchiMate when the same process is supported by several
applications or when a change has wider dependencies.

Do not keep three models solely because three notations exist. Keep each
when it improves a decision, and link it to the others using traceable IDs.
See the [model pack](../reference-architectures/order-to-cash/README.md)
for a concrete example, tools and evidence limitations.
