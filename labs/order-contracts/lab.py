"""Replay synthetic clients against three POST /orders contracts and the LAB-001 store."""
import json
import runpy
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORDER_LAB = runpy.run_path(str(HERE.parent / "order-confirmation" / "lab.py"))
OrderStore = ORDER_LAB["OrderStore"]
Conflict = ORDER_LAB["Conflict"]
VERSIONS = ("original", "optional", "required")


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def request_schema(document):
    """Reject unsupported shapes instead of silently skipping new constraints."""
    body = document["paths"]["/orders"]["post"]["requestBody"]
    schema = body["content"]["application/json"]["schema"]
    if (document["openapi"] != "3.1.0" or body["required"] is not True
            or set(schema) != {"type", "additionalProperties", "properties", "required"}
            or schema["type"] != "object" or schema["additionalProperties"] is not False):
        raise ValueError("Expected a required, closed order object in OpenAPI 3.1.0")
    fields = schema["properties"]
    expected = {"orderId": {"type": "string", "minLength": 1},
                "quantity": {"type": "integer", "minimum": 1, "maximum": 999}}
    if "channel" in fields:
        expected["channel"] = {"type": "string", "enum": ["web", "store"]}
    required = set(schema["required"])
    if fields != expected or not {"orderId", "quantity"} <= required <= fields.keys():
        raise ValueError("Unsupported schema change. Review the fixture validator.")
    return schema


def rejection(schema, payload):
    """The fixed field shapes above are the full scope of this offline check."""
    if not isinstance(payload, dict):
        return "Expected a JSON object"
    for key in schema["required"]:
        if key not in payload:
            return f"Missing required field /{key}"
    fields = schema["properties"]
    extra = payload.keys() - fields.keys()
    if extra:
        return "Unexpected field /channel" if "channel" in extra else "Unexpected field"
    if not isinstance(payload["orderId"], str) or not payload["orderId"]:
        return "/orderId must be a non-empty string"
    quantity = payload["quantity"]
    if type(quantity) is not int and not (type(quantity) is float and quantity.is_integer()):
        return "/quantity must be an integer"
    if not fields["quantity"]["minimum"] <= quantity <= fields["quantity"]["maximum"]:
        return "/quantity must be between 1 and 999"
    if "channel" in payload and payload["channel"] not in fields["channel"]["enum"]:
        return "/channel must be web or store"
    return None


def submit(store, schema, payload):
    error = rejection(schema, payload)
    if error:
        return 422, error
    # The diagnostic channel does not change order identity or quantity.
    try:
        created = store.create(payload["orderId"], int(payload["quantity"]))
    except Conflict:
        return 409, "Order ID reused with different quantity"
    return (201, "Order saved") if created else (200, "Order already saved")


def observe(store, status, message):
    return {"status": status, "message": message, "orders": store.count(),
            "pending": len(store.pending())}


def simulate(folder):
    requests = load("requests.json")
    servers = {}
    for name in VERSIONS:
        document = load(name + ".openapi.json")
        schema = request_schema(document)
        results = {}
        for index, (client, payload) in enumerate(requests.items()):
            # Each pairing creates a new order independently of the other cells.
            with closing(OrderStore(folder / f"{name}-{index}.db")) as store:
                results[client] = observe(store, *submit(store, schema, payload))
        servers[name] = {"version": document["info"]["version"], "schema": schema, "results": results}

    # A mixed rollout can also replay an existing ID. Keep one database across versions.
    replay = []
    sequence = [("original", requests["legacy"]), ("required", requests["legacy"]),
                ("optional", requests["updated"]), ("required", dict(requests["updated"], quantity=3))]
    for name, payload in sequence:
        with closing(OrderStore(folder / "replay.db")) as store:
            result = observe(store, *submit(store, servers[name]["schema"], payload))
            replay.append(dict(result, server=name, request=payload))
    return {"synthetic": True, "operation": "POST /orders", "requests": requests,
            "servers": servers, "replay": replay}
