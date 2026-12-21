"""Validate local catalog references and the optional workshop block contract."""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def unique_strings(value):
    return (isinstance(value, list) and all(isinstance(s, str) and s.strip() for s in value)
            and len(value) == len(set(value)))


def validate(entries, root=ROOT):
    ids = set()
    paths = set()
    for entry in entries:
        for field in ("id", "type", "path", "maturity", "business_symptom"):
            if not isinstance(entry.get(field), str) or not entry[field].strip():
                raise ValueError(f"Missing {field} in {entry.get('id')}")
        key = entry["id"]
        if not re.fullmatch(r"[A-Z]+-[0-9]{3,}", key) or key in ids:
            raise ValueError(f"Invalid or duplicate ID {key}")
        ids.add(key)
        path = (root / entry["path"]).resolve()
        if (Path(entry["path"]).is_absolute() or not path.is_relative_to(root)
                or not path.is_file() or path in paths):
            raise ValueError(f"Invalid or duplicate path for {key} — {entry['path']}")
        paths.add(path)
        if not unique_strings(entry.get("related")) or key in entry["related"]:
            raise ValueError(f"Invalid related IDs for {key}")
        if "block" in entry:
            block = entry["block"]
            if entry["type"] != "pattern" or not isinstance(block, dict):
                raise ValueError(f"Invalid block for {key}")
            for field in ("name", "action", "cost", "check"):
                if not isinstance(block.get(field), str) or not block[field].strip():
                    raise ValueError(f"Missing block {field} for {key}")
            for field in ("needs", "gives"):
                if not unique_strings(block.get(field)) or not block[field]:
                    raise ValueError(f"Invalid block {field} for {key}")
    for entry in entries:
        if not set(entry["related"]) <= ids:
            raise ValueError(f"Unknown related ID for {entry['id']}")
    return len(ids)


if __name__ == "__main__":
    try:
        count = validate(json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))["artifacts"])
    except (ValueError, KeyError, OSError) as error:
        sys.exit(f"Catalog check failed — {error}")
    print(f"Validated {count} catalog artifacts")
