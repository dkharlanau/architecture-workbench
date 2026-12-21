# Reliable order confirmation

**ID:** ARCH-001 · **Maturity:** conceptual model of lab

The diagram is a logical model, not formally compliant C4, ArchiMate or BPMN.
The two SQLite stores represent independent ownership. The simulated relay
combines delivery and acknowledgement in a Python function, not a broker.

```mermaid
flowchart LR
    Customer -->|Order ID| Orders[Order service]
    Orders -->|One local transaction| Store[(Order + outbox)]
    Store -->|Pending event| Relay[Relay]
    Relay -->|Event ID, may repeat| Consumer[Confirmation service]
    Consumer -->|One local transaction| C[(Confirmation store)]
    Consumer -. acknowledgement .-> Relay
    Relay -->|Mark sent| Store
```

The [order contract exercise](../labs/order-contracts/README.md) tests the
first arrow. A rejected request creates no new intent. A previous attempt
with the same ID may already have committed an order and an intent.

The [alert exercise](../labs/order-confirmation/ALERTS.md) watches the
pending intent at the order service. The receiver can already have the
confirmation while that intent still appears overdue. Operations needs
a way to check the receiver by ID.

### Fault sequence

```mermaid
sequenceDiagram
    participant O as Order service
    participant R as Relay
    participant C as Confirmation service
    O->>O: Commit order and outbox
    R->>C: Deliver order event
    C->>C: Commit confirmation
    Note over R,C: Relay loses acknowledgement
    R->>C: Deliver same event again
    C->>C: Identify existing confirmation
    C-->>R: Acknowledge
    R->>O: Mark event sent
```

The customer-facing completion status should be based on the business fact
and exception state, not only on successful transport calls.
