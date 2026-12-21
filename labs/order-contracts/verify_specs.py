# /// script
# requires-python = ">=3.11"
# dependencies = ["openapi-spec-validator==0.9.0", "jsonschema==4.26.0"]
# ///
"""Optional independent check. Run with uv run --python 3.11 labs/order-contracts/verify_specs.py."""
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator
from openapi_spec_validator import validate

from lab import load, simulate


def main():
    with TemporaryDirectory() as folder:
        report = simulate(Path(folder))
    for name, server in report["servers"].items():
        spec = load(name + ".openapi.json")
        validate(spec)
        operation = spec["paths"]["/orders"]["post"]
        body = operation["requestBody"]["content"]["application/json"]
        validator = Draft202012Validator(body["schema"])
        validator.validate(body["example"])
        for client, payload in report["requests"].items():
            status = server["results"][client]["status"]
            if str(status) not in operation["responses"] or validator.is_valid(payload) != (status == 201):
                raise ValueError(f"Unexpected response for {client} with {name}")
        print(f"{name} · valid OpenAPI and example · {len(report['requests'])} request decisions agree")


if __name__ == "__main__":
    main()
