"""Validate stable IDs, required fields, safe file paths and related IDs."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
catalog = json.loads((root / "catalog.json").read_text())
entries = catalog["artifacts"]
ids = {entry["id"] for entry in entries}
assert len(ids) == len(entries), "Duplicate ID"
assert len({entry["path"] for entry in entries}) == len(entries), "Duplicate path"
for entry in entries:
    for field in ("id", "type", "path", "maturity", "business_symptom", "related"):
        assert field in entry, f"Missing {field}: {entry}"
    path = (root / entry["path"]).resolve()
    assert path.is_relative_to(root) and path.is_file(), f"Invalid artifact path: {path}"
    assert set(entry["related"]) <= ids, f"Invalid related ID: {entry['id']}"
    assert entry["id"] not in entry["related"], "Self link"
print(f"Validated {len(entries)} catalog artifacts")
