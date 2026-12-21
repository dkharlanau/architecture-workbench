# Can an old till still place an order?

**LAB-009 · API owner · Synthetic requests and SQLite**

A retailer wants to identify the sales channel on each order. Web checkout
can change today. Store tills take a month to update, and some upload queued
orders when they reconnect. Store managers need every valid sale to survive
the change.

**Predict the first deployment.** Would you update tills first, accept
both formats first, or require the new field first? Then imagine rolling
back one server after the first updated till goes live.

## Try it in three minutes

From the repository root run `python3 tools/workbench.py cycle` and open
`.workbench/contracts.html`. For a fresh comparison in the terminal use

```sh
python3 tools/workbench.py demo contracts
python3 tools/workbench.py demo contracts --json
```

1. **Hold the client fixed.** Choose Old till. Try Optional, then Required.
   Make a prediction before revealing each result. Which property changed?
2. **Reverse the direction.** Choose New till and Original. Inspect the
   request schema. Which rule prevents you from updating tills first?
   Now compare Null and Old till on Optional.
3. **Reopen the same order.** Choose a deployment plan and open the retry
   example. Look at the second response. Can you conclude that the store
   has no order?

## Read the contract

All three snapshots describe the same `POST /orders` operation with an
`application/json` body. The old till sends this [sample](requests.json).

```json
{"orderId": "O-17", "quantity": 2}
```

The updated till adds one property.

```json
{"orderId": "O-17", "quantity": 2, "channel": "store"}
```

| OpenAPI file | What the server expects |
|---|---|
| [Original 1.0.0](original.openapi.json) | Only `orderId` and `quantity`. Extra fields are rejected. |
| [Optional 1.1.0](optional.openapi.json) | If present, `channel` must be `web` or `store`. |
| [Required 2.0.0](required.openapi.json) | The body must also include `channel`. |

The [OpenAPI 3.1.0 request body](https://spec.openapis.org/oas/v3.1.0.html#request-body-object)
has `required: true` in every file. That setting requires the body itself.
Inside its schema, the [required property list](https://json-schema.org/understanding-json-schema/reference/object#required)
names the fields that must be present. Sending `null` supplies a value.
Our string rule rejects it. The original server uses
`additionalProperties: false`, which explains why the reverse direction matters.

```text
Till sends O-17 → Validate request → Look up order ID → New order + pending intent
                         │                  ├─ Same quantity → Return existing order
                         │                  └─ New quantity  → Report conflict
                         └─ Invalid body → Stop before the lookup
```

<details>
<summary>Check the observed results</summary>

Each cell starts with a fresh [order store](../order-confirmation/lab.py).

| Request | Original | Optional | Required |
|---|---:|---:|---:|
| Old till | 201 | 201 | 422 |
| New till | 422 | 201 | 201 |
| Explicit null | 422 | 422 | 422 |
| Unknown channel, fax | 422 | 422 | 422 |
| Zero units | 422 | 422 | 422 |

Each 201 saved one order and one pending confirmation intent. Each 422
left the fresh store empty. Required reports `Missing required field /channel`
for the old request. Original reports `Unexpected field /channel` for
the new one. No confirmation was sent.

**Change one assumption.** The replay now reopens one database after each
call. Original saves O-17 and returns 201. Required rejects a repeat of the
old request with 422. Optional receives the updated request and returns 200
for the existing order. Required receives a valid body with a different
quantity and returns 409. One order for two units and one pending intent
survive all four calls. A rejection tells you about this attempt only.

</details>

## Decision record and migration plan

**Proposed for this retailer.** The API owner keeps the optional contract
while both populations are active. Channel is diagnostic metadata. The lab
validates it and excludes it from order identity. It does not store the
channel or assign one to an old request. Revisit this decision if channel
changes price, tax, fulfilment or permissions.

| Stage and owner | Evidence to continue | When to stop |
|---|---|---|
| 1. API owner inventories callers | Identify online clients, offline tills, gateways, queues, their owners and maximum replay age. Confirm current accepted bodies. | Unknown senders or replay windows keep the old format in scope. |
| 2. Platform team deploys Optional | Both valid requests pass on every receiving version and route. Invalid examples still fail before a write. | Any old server still rejecting channel blocks new senders. |
| 3. Client owners enable channel gradually | Compare acceptance, 422 reasons, saved order counts and pending intents by client version. Check one reconnected till. | On an unexpected rejection, pause the rollout, retain queued IDs and investigate prior writes. |
| 4. API owner considers Required | All owners confirm migration. No valid omissions remain over the agreed offline and retry window. Drain or route older queued requests. | Keep Optional while evidence is incomplete. Continue to accept both formats if there is no business need to tighten the rule. |

**Rollback.** Restore Optional on every receiving route if enforcement
breaks a caller. Updated clients can already have queued the new field, so
rolling back to Original can introduce another failure. Reconcile by order
ID before replay. Never change the quantity just to pass a retry.

Doing nothing preserves old sales but delays channel reporting. A separate
version can isolate a mandatory business rule, at the cost of operating two
contracts and migrating callers explicitly. Requiring the field on the
existing route immediately breaks the old example.

## Repeat the checks

```sh
python3 -m unittest discover -s labs/order-contracts -v
```

The standard library [tests](test_contracts.py) exercise 15 in-process
pairings, the shared-store replay and four HTTP requests to a temporary
loopback server. The [runner](lab.py) recognises only these closed order
schemas. A separate check validates all three OpenAPI documents, their
examples and the 15 decisions with independent libraries.

```sh
uv run --python 3.11 labs/order-contracts/verify_specs.py
```

This optional [script](verify_specs.py) pins its validators. The first run
may download them. No external order API is contacted. Neither check covers
real till software, generated clients, response deserialisation, production
gateways or the meaning of the channel in downstream reporting.

## Teach it back

An AI tool now requires a warehouse ID. Some older agents send only a
product ID. Which version can accept both requests? What changes if the
wrong warehouse would reserve the wrong stock?

<details>
<summary>One defensible answer</summary>

Accept both formats only if the old behaviour remains well defined and
safe. If the warehouse cannot be determined, keep a separate contract
for the new workflow and require an explicit choice before reserving stock.
Do not invent a warehouse to satisfy the schema.

</details>

Ask [$api-contract-review](../../skills/api-contract-review/SKILL.md) to
challenge your rollback. Follow the [order model](../../reference-architectures/order-confirmation.md)
to see what can still fail after the API accepts a request.
