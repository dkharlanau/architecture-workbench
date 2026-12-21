# Kafka, TIBCO EMS, RabbitMQ and HiveMQ: choosing a messaging architecture

**ID:** CMP-003 · **Maturity:** source-informed decision aid · **Reviewed:** 2026-12-20

## The problem

A fictional manufacturer needs to receive readings from intermittently connected
devices, preserve business events for several independent teams, and distribute
fulfilment tasks to workers. Should it adopt one messaging platform or combine
several? The requirements below are teaching assumptions, not measured capacity
or a real customer's requirements.

**After this project you should be able to** trace one message across the
system, explain where it can be lost or duplicated, and defend a choice with
explicit assumptions and acceptance tests.

```text
Device -- MQTT --> device ingress -- event --> retained history --> analytics
                         |                        |
                         +-- business rule -------+--> task --> worker --> result
```

The boxes are responsibilities, not a mandate to install three products.
Start with a managed service, an existing platform, or direct communication if
it meets the requirements and operations budget.

## Follow one pickup through four possible designs

In [WB-102](../../labs/pickup-recovery/README.md), a scanner reports nine
boxes for P3. The approved list says one. The warehouse lead checks the
evidence. The system records one release. A retry must leave that count at one.

Separate the three messages before choosing a product.

```text
ScanObserved(P3, 9)     → evidence from a device
ReleasePickup(P3)       → a request that the warehouse may refuse
PickupReleased(P3, 1)   → a fact that reporting teams can read
```

The following are alternatives at different points in this flow. Start
with the existing warehouse system if it already meets the recovery needs.

| Business question | First option to test | Failure to create | What the owner should check |
|---|---|---|---|
| Can a scanner go offline? | [HiveMQ and MQTT](https://www.hivemq.com/blog/mqtt-essentials-part-7-persistent-session-queuing-messages/) | Disconnect the device before it sends the scan. Then disconnect a subscriber after the broker receives it. | Device support compares the local buffer and the subscriber session. The broker cannot restore an unsent scan. |
| Can the current Java application accept requests? | [TIBCO EMS queues](https://docs.tibco.com/pub/ems/10.5.0/doc/pdf/TIB_ems_10.5.0_user_guide.pdf?id=0#page=49) | Stop the consumer, send a persistent request, then restart it. | The integration team checks the queue, delivery settings and final release ID. |
| Can another worker finish a request? | [RabbitMQ queue](https://www.rabbitmq.com/docs/confirms) | Close the worker connection after saving P3, before manual acknowledgement. | Operations checks redelivery and counts one saved release. |
| Can a new team rebuild yesterday’s report? | [Kafka consumer groups](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html) | Start a new group at the earliest available offset. | The data team compares retained event IDs with the release register. A report replay must never send a new command. |

**A useful distinction.** A durable EMS subscription can save messages for an
existing subscriber during an outage, within expiry and storage limits.
A new Kafka group can read earlier records that are still available. Ask
whether the team was already subscribed when the event happened.
See [EMS durable subscribers, 8.7](https://docs.tibco.com/pub/ems/8.7.0/doc/html/users-guide/durable-subscribers-.htm).
Confirm these behaviours in the intended versions and configurations.

**Proposed decision.** Keep release authority in the warehouse register.
For a small closed batch, start with the register alone. If workers must
process requests independently, compare an existing EMS queue with RabbitMQ.
Add a history service when teams need independent replay. Evaluate MQTT when
devices need it. Each extra handoff needs an owner and a way to find missing
events. For example, save the release and its outgoing event together using
an [outbox](../../patterns/transactional-outbox.md) where the store allows it.

Open **Release P3** to try these questions beside the local experiment.
The four pickup broker tests are proposals. For measured sensor results, see [LAB-004](../../labs/sensor-handoff/README.md). The SQLite lab covers the release only.

## Four starting models

- **Apache Kafka:** a partitioned event log. Producers append records;
  consumer groups read independently and track offsets. Records remain
  available according to retention and compaction settings, not simply until
  one consumer finishes. Think: several teams reprocess order events.
- **TIBCO Enterprise Message Service (EMS)** connects applications through
  queues and topics. Existing Java Message Service (JMS) clients may already
  use these interfaces. Compare the cost of keeping existing destinations,
  subscriptions and monitoring with the cost of changing client code.
  This discussion covers EMS only. Other TIBCO products have different roles.
- **RabbitMQ:** a message broker with exchanges and routing to queues. Workers
  normally share a queue and acknowledge work after processing. RabbitMQ also
  offers persistent, replayable streams: choosing RabbitMQ does not necessarily
  mean giving up replay.
- **HiveMQ:** an MQTT broker and platform for connecting MQTT clients. Devices
  publish to hierarchical topics and subscribers receive matching messages.
  MQTT is the protocol; HiveMQ is one implementation. Persistent sessions,
  retained messages and QoS solve different problems; none is a general event
  history. HiveMQ has multiple editions and deployment options: verify the
  specific edition, limits and licence before choosing.

## Log, work queue and device connections

| Question | Kafka topics | RabbitMQ queues / streams | HiveMQ / MQTT |
|---|---|---|---|
| Natural starting point | Shared event history and independent processing | Routed work and messaging; streams for retained logs | Device connectivity and topic-based pub/sub |
| Who gets a message? | Each consumer group can read it; partitions are assigned among group members | A queue distributes work across its consumers; multiple queues can receive a routed copy. Stream consumers read independently | Matching subscribers receive it; MQTT 5 shared subscriptions can distribute work, subject to broker support |
| Read it again? | Yes, within configured retention and available offsets; compaction can remove older records | Acknowledged queue messages are removed; streams can be reread within retention | Persistent sessions queue eligible messages for a reconnecting subscriber, subject to expiry and limits; retained message provides latest retained value per topic, not a log |
| Ordering | Within a partition, in log order; no global topic order | Queue order can change in practice with competing consumers, requeue or priority; stream has ordered offsets | Depends on topic, publisher, QoS, connection and subscription; no global cross-topic order |
| When a consumer fails | Resume from committed offsets; processing and committing separately can cause duplicates or loss | Manual acknowledgement allows unacknowledged deliveries to be redelivered; handling must tolerate duplicates | Reconnect and session configuration matter; QoS 1 can duplicate; QoS 2 is scoped to protocol delivery, not the entire business transaction |
| Operational question | Retention, partitions, replication, lag and schema ownership | Queue type, routing, confirms, acknowledgements, backlog and dead-letter handling | Device identity, session expiry, topic permissions, fleet connections and edition limits |

For Kafka, preserve per-order order by deliberately assigning records for an
order to the same partition. Verify partitioning and what happens when partition
count changes; parallel processing and external effects can still reorder work.
For RabbitMQ, queues and streams have different trade-offs, and queue type
matters for durability and replication. For MQTT, the broker-to-subscriber
delivery QoS is bounded by the published QoS and the subscription QoS.

RabbitMQ also has an MQTT plugin. Its [documented limitations](https://www.rabbitmq.com/docs/mqtt)
include no MQTT QoS 2 or shared subscriptions as of this review; verify the
documentation for the actual release. HiveMQ's documented MQTT features
include both, but their availability and operational guarantees depend on the
chosen edition and configuration. Protocol support alone is not a substitute
for testing the device fleet.

## Follow one example

1. Device `sensor-17` reconnects and publishes reading `evt-42` at MQTT QoS 1.
   If acknowledgement is lost, it may publish again. The ingress validates its
   identity and preserves the event ID and device timestamp.
2. A bridge writes the reading to an event stream. Its acknowledgement and
   retry rules must be investigated: successful MQTT receipt alone does not
   prove the event reached Kafka. A durable handoff and reconciliation may be
   needed; define who owns failures.
3. Analytics and an alert service independently consume the event. The alert
   service deduplicates by event ID, applies its rule, and creates a task with
   a stable task ID. Persist the decision and outgoing intent atomically where
   possible, or reconcile them.
4. A worker handles the task and commits its result before acknowledging the
   queue message. A crash after commit but before acknowledgement causes a
   retry. An idempotent result write prevents a second business effect.

This can be implemented using HiveMQ + Kafka + RabbitMQ, but that is **one
candidate architecture**, not a demonstrated implementation. Each extra bridge
adds failure, observability, ownership and cost. An MQTT broker and a database
or a single RabbitMQ deployment may suffice if replay, scale, protocol features
and reliability requirements permit. Conversely Kafka plus device ingestion may
be enough if no separate task broker is needed.

## What a confirmation actually proves

| Signal | Scope | Still needs proof |
|---|---|---|
| MQTT QoS 1 acknowledgement | A protocol exchange between adjacent MQTT peers | Downstream persistence and business processing |
| Kafka producer acknowledgement | Broker acceptance under the selected producer and replication settings | Consumer processing and external side effects |
| RabbitMQ publisher confirm | Broker-side handling of the publish under the routing and queue configuration | Routing to an intended queue and consumer completion; handle unroutable returns separately |
| RabbitMQ consumer acknowledgement | Consumer tells the broker it handled a delivery | Correct business outcome and cross-system consistency |

Neither a broker acknowledgement nor MQTT QoS 2 establishes exactly-once
payment, stock movement or alert delivery across a database and external API.
Define stable IDs, transactional boundaries, retry limits, reconciliation and
an owner for unresolved exceptions. Consider the existing
[outbox](../../patterns/transactional-outbox.md) and
[idempotent consumer](../../patterns/idempotent-consumer.md) patterns.

## Decision exercise

Assume 5,000 sensors can disconnect for up to 30 minutes. Three independent
teams need seven days of event history. A fulfilment task must cause at most
one database effect even if a worker crashes. These are **hypothetical**, not
verified product limits. The business has not specified event rate, payload
size, tolerated loss, latency or budget.

1. List those missing requirements and estimate the backlog from the chosen
   rate, offline period and payload size, allowing for metadata and replication.
2. Sketch two viable options, one using an existing platform with minimal new
   infrastructure and one combining specialised components. Include operating
   costs, failure ownership, security and licensing assumptions.
3. Define where device sessions expire, how long events are retained, the
   partition key, task ID, acknowledgement boundary and dead-letter policy.
4. Explain what happens if the device acknowledgement is lost; the bridge is
   offline for 31 minutes; the worker crashes after database commit; or a
   consumer starts eight days later. State what cannot be recovered and who
   reconciles it.
5. Write an ADR using [the template](../../templates/adr.md), including a
   decision trigger and the following checks. Present the choice in two minutes.

**Acceptance checks for a future implementation:** duplicate `evt-42` and a
replayed task produce one intended business effect; no silent loss when the
bridge is unavailable within the agreed recovery window; missed history is
detected once retention expires; access is limited by device identity; and
operators can identify oldest unprocessed event, backlog and failed handoffs.
Set numerical targets with stakeholders. Test the actual chosen versions and
failure configuration. [LAB-004](../../labs/sensor-handoff/README.md) covers selected handoffs. Fleet monitoring and identity remain open.

## Evidence and next work

Sources reviewed 2026-12-20; documentation is capability evidence, not a
benchmark. Verify version-specific details and service terms before a decision.

- [Kafka 4.1 introduction](https://kafka.apache.org/41/documentation.html) and
  [consumer groups](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html): logs, partitions, retention and consumption.
- [RabbitMQ queues](https://www.rabbitmq.com/docs/queues),
  [streams](https://www.rabbitmq.com/docs/streams),
  [publisher confirms and consumer acknowledgements](https://www.rabbitmq.com/docs/confirms), and
  [MQTT plugin](https://www.rabbitmq.com/docs/mqtt): routing, recovery and protocol limits.
- [HiveMQ MQTT architecture](https://docs.hivemq.com/hivemq-platform/connect/publish-subscribe-architecture.html),
  [broker feature overview](https://docs.hivemq.com/hivemq/latest/user-guide/),
  [persistent sessions](https://www.hivemq.com/blog/mqtt-essentials-part-7-persistent-session-queuing-messages/),
  and [Kafka extension](https://docs.hivemq.com/hivemq-kafka-extension/4.28/index.html): MQTT semantics and one possible integration. The extension is an enterprise product; check entitlement.

[LAB-004](../../labs/sensor-handoff/README.md) records 18 local cases on Kafka, RabbitMQ and HiveMQ CE, including a Python bridge. Next, run the EMS plan and measure recovery time and cost before deployment.
