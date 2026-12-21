---
name: api-contract-review
description: Review a proposed API contract change for mixed client and server versions. Use for request or response compatibility, breaking field changes, rollout order, rollback and queued retries.
---

# Can the old client still do its job?

Identify the operation, business effect, currently supported callers and
server versions. Ask which old requests may survive in queues, offline
devices or retry stores. If examples are unavailable, mark the gap. Work
from synthetic payloads and local contracts.

## Map the change

Compare the old and proposed contract for the same method, path, status
and media type. Distinguish a required body from required properties,
absence from null, and a default in documentation from a value the service
actually supplies. Check unknown properties, allowed values and changed
business meaning. For responses, reverse the direction and check what
each client can read, including error bodies.

## Test both directions

Use old and updated clients against each server that can receive traffic.
Include a control, the smallest failing request and a negative example
that should stay invalid. Record the result and durable effect separately.
Repeat an existing ID across an upgrade. If the first reply was lost,
check the receiver before proposing another business operation.

For a lesson, use [LAB-009](../../labs/order-contracts/README.md). Ask for
a prediction before showing the evidence. From the Workbench root run

```sh
python3 tools/workbench.py demo contracts --json
```

Read `servers` for fresh submissions and `replay` for one shared order.
The lab tests a specific request shape. Do not use its validator to certify
an arbitrary schema. If you cannot run the example, label the recorded run.

## Report a decision

Give a compatibility table with client, server, expected and observed
status, saved effect and evidence gaps. Name the first unsafe deployment
order and why it fails. Recommend a staged rollout, a signal to stop, a
rollback that still accepts requests already emitted and the owner who
decides when old clients can retire. If semantics must change, compare a
separate version with keeping the existing contract.
