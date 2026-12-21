# Development backlog

Pick a question that changes a decision. Each open item has a stable ID, an
owner role and a way to tell when the work is ready. These roles describe
responsibility. They do not imply that someone has accepted an assignment.

P0 closes a gap in a current lesson. P1 adds a useful decision or test.
P2 depends on stronger evidence of demand. Within a priority, local feedback
moves an item up. File order breaks ties. See the [factory guide](factory/README.md).

## WB-115 · P1 · Can EMS recover an interrupted reading?

**Owner** — Platform engineer. **Start** — [EMS test plan](labs/sensor-handoff/README.md).

**Done when** a licensed disposable server and matching client have versioned
logs for all five cases, including expiry and redelivery. Compare the saved IDs
with the plan and document any unsupported behaviour. Keep credentials private.
