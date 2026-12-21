"""Compare real tool exports with the synthetic Order-to-Cash pack."""
from collections import Counter
from pathlib import Path
from decimal import Decimal
import argparse
import json
import re
import xml.etree.ElementTree as ET

if __package__:
    from .check_models import A, B, PACK, check_archimate, check_bpmn, check_c4, check_pack
else:
    from check_models import A, B, PACK, check_archimate, check_bpmn, check_c4, check_pack

LAB = PACK.parents[1] / "labs/model-import"
EVIDENCE = LAB / "evidence"


def same(label, expected, actual):
    if expected != actual:
        raise ValueError(f"{label} changed. Expected {expected!r}, found {actual!r}")


def compare_xml(original, exported, parent="model"):
    """Keep ownership and waypoint order. Ignore only formatting and Archi's explicit styles."""
    name = original.get("id") or original.get("identifier") or parent
    same(name, original.tag, exported.tag)
    attrs = dict(exported.attrib)
    if original.tag == A+"model":
        attrs.pop("{http://www.w3.org/2001/XMLSchema-instance}schemaLocation", None)
    def normalize(values):
        return {k: Decimal(v) if k in {"x","y","w","h","width","height"} else v for k,v in values.items()}
    same(name, normalize(original.attrib), normalize(attrs))
    same(name, (original.text or "").strip(), (exported.text or "").strip())
    children = [e for e in exported if e.tag != A+"style"]
    same(name+" children", len(original), len(children))
    def order(items):
        # Diagram libraries can reorder labelled siblings when saving.
        if any(e.get("id") or e.get("identifier") for e in items):
            return sorted(items, key=lambda e: e.get("id") or e.get("identifier") or "")
        return items
    for left, right in zip(order(original), order(children)):
        compare_xml(left, right, name)


def c4_review(path):
    source = PACK / "workspace.dsl"
    dsl = source.read_text()
    model = json.loads(path.read_text())
    objects = {}
    by_id = {}
    links = []
    for group, kind in (("people","person"), ("softwareSystems","softwareSystem")):
        for obj in model["model"][group]:
            for item in [obj, *obj.get("containers", [])]:
                key = item["properties"]["structurizr.dsl.identifier"]
                if item is not obj:
                    same("Container owner", "portal", obj["properties"]["structurizr.dsl.identifier"])
                by_id[item["id"]] = key
                objects[key] = (kind if item is obj else "container", item["name"])
                links.extend(item.get("relationships", []))
    same("C4 declarations", check_c4(source), objects)
    expected = re.findall(r'^\s*(\w+) -> (\w+) "([^"]+)"(?: "([^"]+)")?', dsl, re.M)
    actual = [(by_id[r["sourceId"]], by_id[r["destinationId"]], r["description"], r.get("technology",""))
              for r in links if "linkedRelationshipId" not in r]
    same("C4 handoffs", Counter(expected), Counter(actual))
    explicit = {r["id"]: r for r in links if "linkedRelationshipId" not in r}
    implied = []
    for r in links:
        if "linkedRelationshipId" in r:
            base = explicit[r["linkedRelationshipId"]]
            same("Implied link label", base["description"], r["description"])
            implied.append((by_id[r["sourceId"]], by_id[r["destinationId"]]))
    same("Implied paths", sorted([("customer","portal"),("sales","portal"),("portal","erp")]), sorted(implied))
    # Expected memberships for the three include-all views in this specific pack.
    expected_members = {
        "systemLandscape":"customer sales warehouse finance portal erp wms bank",
        "systemContext":"customer sales portal erp",
        "container":"customer sales ui api db relay erp",
    }
    views = {}
    for kind in ("systemLandscape", "systemContext", "container"):
        view, = model["views"][kind+"Views"]
        views[kind] = view["key"]
        members = {item["id"] for item in view["elements"]}
        same(view["key"]+" members", set(expected_members[kind].split()), {by_id[i] for i in members})
        expected_refs = {r["id"] for r in links if {r["sourceId"], r["destinationId"]} <= members}
        same(view["key"]+" arrows", expected_refs, {r["id"] for r in view["relationships"]})
        for ref in view["relationships"]:
            rel, = [r for r in links if r["id"] == ref["id"]]
            if not {rel["sourceId"], rel["destinationId"]} <= members:
                raise ValueError("Missing endpoint in "+view["key"])
    same("C4 views", dict(re.findall(r'^\s*(systemLandscape|systemContext|container)(?: portal)? "([^"]+)"', dsl, re.M)), views)
    return {"elements":len(objects), "explicit":len(actual), "implied":len(links)-len(actual),
            "views":list(views.values()), "links":actual}


def review(folder=EVIDENCE):
    check_pack()
    bpmn, archi = folder/"export.bpmn", folder/"export.xml"
    process, enterprise = ET.parse(bpmn).getroot(), ET.parse(archi).getroot()
    compare_xml(ET.parse(PACK/"order-to-cash.bpmn").getroot(), process)
    compare_xml(ET.parse(PACK/"order-to-cash.archimate.xml").getroot(), enterprise)
    nodes, lanes, ends = check_bpmn(bpmn)
    elements, relations = check_archimate(archi)
    facts = json.loads((folder/"bpmn.json").read_text())
    same("bpmn-js warnings", [], facts["warnings"])
    flows = {e.get("id"):e for e in process.iter(B+"sequenceFlow")}
    same("Rendered flow IDs", sorted(flows), facts["flows"])
    trace = json.loads((PACK/"traceability.json").read_text())
    outcomes = []
    for item in trace["outcomes"]:
        key = item["bpmn"]
        same(key, item["owner"], lanes[key])
        outcomes.append([key, nodes[key].get("name"), lanes[key], item["classification"]])
    same("Terminals", ends, {o[0] for o in outcomes})
    return {"c4":c4_review(folder/"workspace.json"),
            "bpmn":{"flows":len(flows), "outcomes":outcomes, "version":facts["version"]},
            "archi":{"elements":len(elements), "relationships":len(relations),
                     "views":{v.get("identifier"):v.findtext(A+"name") for v in enterprise.iter(A+"view")},
                     "styles":len(list(enterprise.iter(A+"style")))}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=EVIDENCE)
    print(json.dumps(review(parser.parse_args().folder), indent=2))
