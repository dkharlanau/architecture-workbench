# Roadmap

The [backlog](BACKLOG.md) holds the open work. This page explains the order
and the evidence that would justify moving forward.

## Ready to teach · Recovery and decision defence

The labs cover lost confirmations, disputed pickups, concurrent requests,
[retry limits during an outage](labs/retry-policy/README.md),
[compensation after a cancellation](labs/reservation-recovery/README.md),
[an API upgrade with old clients](labs/order-contracts/README.md)
and [mixed event versions during replay](labs/event-replay/README.md).
[WB-104](exercises/decision-defence/README.md) adds an independent attempt
and a guided revision. The scoring criteria still need learner trials.

## Now · Check the boundaries

The [Order-to-Cash model pack](reference-architectures/order-to-cash/README.md)
has [versioned import evidence](labs/model-import/README.md). The [messaging comparison](projects/messaging-platforms/README.md)
now has [three broker runs and a bridge test](labs/sensor-handoff/README.md). A licensed EMS run remains open.
The [order access lab](labs/order-access/README.md) checks who may
release an order. The [alert exercise](labs/order-confirmation/ALERTS.md)
shows how a restart changes the opening time and why a late first scan
can hide part of a delay.

**Ready to expand when** each completed example has a reproducible check,
a short explanation, an evidence limit and a reason to reconsider. See
WB-115 for the evidence required from EMS.

## Transfer the design to a new problem

The [shared session comparison](labs/shared-sessions/README.md) explores
how two facilitators can keep one current draft across a restart.
The [returns exercise](labs/return-deadline/README.md) tests when the
same recovery blocks can meet a shorter deadline. The
[MCP timeout exercise](labs/ai-observability/README.md#did-the-timed-out-tool-already-save-the-credit)
traces a lost reply and checks the original credit time. The local trace
viewer labels missing and ambiguous links in a partial recording.

Use the [factory guide](factory/README.md) to take one item through a full
cycle. The [change log](CHANGELOG.md) keeps completed work separate.

## Technology practice track

The [local API lab](labs/technology-api/README.md) provides a starting point
for Bruno and Postman practice. Collections and an OpenAPI contract for this
mock remain to be built. The [sensor lab](labs/sensor-handoff/README.md) has
separate Kafka and HiveMQ experiments; customer replication, learner outcomes
and a physical-device test remain open. Use the [technology radar](radar/README.md)
to distinguish candidates from demonstrated skills.
