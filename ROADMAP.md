# Roadmap

Prioritize the ability to use an idea, not the number of documents.
Each issue is complete only when the learner can explain the trade-off and
produce a concrete artifact. These are proposed, not completed items.

| Priority | Investigation | Deliverable and acceptance evidence |
|---|---|---|
| P0 | Architecture Modeling — model pack delivered | [Order-to-Cash model pack](reference-architectures/order-to-cash/README.md); next verify import/rendering in modelling tools and try the learner exercise |
| P0 | Kafka vs RabbitMQ | Compare delivery, retention, routing, replay and operational ownership; demonstrate a use case in each |
| P0 | Saga | Simulate failure after payment and stock reservation; show compensation and reconciliation |
| P0 | Retry and circuit breaker | Measure requests and recovery under a fault; compare bounded retries with immediate retry |
| P1 | API contracts | OpenAPI example and compatibility tests |
| P1 | Data contracts and CDC | Demonstrate an event schema change and reconciliation |
| P1 | Observability | Define business completion SLI, SLO, correlation and alert |
| P1 | OAuth, JWT and mTLS | Diagram trust boundaries and compare identity and transport authentication |
| P1 | AI architecture review | Evaluate review skill against synthetic cases with explicit rubrics |
| P2 | Deployment and operations | Compare one-process, container and managed deployment approaches |

For each investigation deliver a one-page explanation, a model or reproducible
tool, decision criteria, evidence and a short learner exercise.

## Technology practice track

- P0: local API lab, Bruno and Postman collections, OpenAPI contract and executed checks.
- P0: Kafka runnable customer replication demo with replay and duplicate handling.
- P1: HiveMQ MQTT telemetry demo with reconnect and QoS exercises.
- P1: validate local Apple Silicon compatibility and record learner outcomes.
