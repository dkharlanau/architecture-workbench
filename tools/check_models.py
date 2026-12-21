"""Consistency checks for the Workbench's Order-to-Cash model pack.

This is a deliberately scoped checker, not a full parser or conformance
validator for C4, BPMN, or ArchiMate.
"""
from __future__ import annotations

import argparse
from collections import defaultdict, deque
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

B = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"
BD = "{http://www.omg.org/spec/BPMN/20100524/DI}"
DC = "{http://www.omg.org/spec/DD/20100524/DC}"
DI = "{http://www.omg.org/spec/DD/20100524/DI}"
A = "{http://www.opengroup.org/xsd/archimate/3.0/}"
XSI = "{http://www.w3.org/2001/XMLSchema-instance}type"
ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "reference-architectures/order-to-cash"
ACTIVITIES = {"task", "userTask", "serviceTask", "intermediateCatchEvent"}
FLOW_NODES = ACTIVITIES | {"startEvent", "endEvent", "exclusiveGateway"}


class ModelError(ValueError):
    """A pack invariant failed."""


def demand(condition, message):
    if not condition:
        raise ModelError(message)


def indexed(elements, attribute):
    result = {}
    for element in elements:
        eid = element.get(attribute)
        demand(eid and eid not in result, f"Missing or duplicate {attribute}: {eid}")
        result[eid] = element
    return result


def local(tag):
    return tag.split("}", 1)[-1]


def walk(start, edges):
    visited = set()
    pending = deque(start)
    while pending:
        current = pending.popleft()
        if current not in visited:
            visited.add(current)
            pending.extend(edges[current] - visited)
    return visited


def check_bpmn(path):
    doc = ET.parse(path).getroot()
    indexed((e for e in doc.iter() if e.get("id")), "id")
    process = doc.find(B+"process")
    demand(process is not None, "BPMN process missing")
    demand(process.get("isExecutable") == "false", "Pack must stay explicitly non-executable")
    nodes = indexed((e for e in process if local(e.tag) in FLOW_NODES), "id")
    flows = indexed(process.findall(B+"sequenceFlow"), "id")
    lanes = indexed(process.findall(".//"+B+"lane"), "id")
    membership = {}
    for lane_id, lane in lanes.items():
        for ref in lane.findall(B+"flowNodeRef"):
            demand(ref.text in nodes, f"Unknown lane node {ref.text}")
            demand(ref.text not in membership, f"Duplicate lane assignment: {ref.text}")
            membership[ref.text] = lane_id
    demand(set(membership) == set(nodes), "Every flow node must have one lane")

    outgoing = defaultdict(set); incoming = defaultdict(set)
    predecessors = defaultdict(set); successors = defaultdict(set)
    for fid, sf in flows.items():
        source, target = sf.get("sourceRef"), sf.get("targetRef")
        demand(source in nodes and target in nodes, f"Broken sequence flow: {fid}")
        outgoing[source].add(fid); incoming[target].add(fid)
        successors[source].add(target); predecessors[target].add(source)
    starts = {nid for nid,n in nodes.items() if local(n.tag) == "startEvent"}
    ends = {nid for nid,n in nodes.items() if local(n.tag) == "endEvent"}
    demand(len(starts) == 1 and ends, "Expected one start and at least one end")
    for nid, n in nodes.items():
        demand({e.text for e in n.findall(B+"incoming")} == incoming[nid],
               f"Incoming sequence flow declarations disagree: {nid}")
        demand({e.text for e in n.findall(B+"outgoing")} == outgoing[nid],
               f"Outgoing sequence flow declarations disagree: {nid}")
        if nid in starts: demand(not incoming[nid], "Start has incoming flow")
        if nid in ends: demand(not outgoing[nid], "End has outgoing flow")
        if local(n.tag) == "exclusiveGateway":
            labels = [flows[f].get("name") for f in outgoing[nid]]
            demand(len(labels) == 2 and set(labels) == {"Yes", "No"},
                   f"Gateway missing distinct Yes/No outcomes: {nid}")
        if local(n.tag) == "intermediateCatchEvent":
            message_def = n.find(B+"messageEventDefinition")
            messages = {m.get("id") for m in doc.findall(B+"message")}
            demand(message_def is not None and message_def.get("messageRef") in messages,
                   f"Missing payment message definition: {nid}")
    demand(walk(starts, successors) == set(nodes), "Unreachable BPMN flow node")
    demand(walk(ends, predecessors) == set(nodes), "BPMN flow node cannot reach an end")

    plane = doc.find(".//"+BD+"BPMNPlane")
    demand(plane is not None and plane.get("bpmnElement") == process.get("id"),
           "BPMN diagram references wrong process")
    shapes = indexed(plane.findall(BD+"BPMNShape"), "bpmnElement")
    edges = indexed(plane.findall(BD+"BPMNEdge"), "bpmnElement")
    demand(set(shapes) == set(nodes) | set(lanes), "BPMN diagram shape coverage mismatch")
    demand(set(edges) == set(flows), "BPMN diagram edge coverage mismatch")
    geom = {}
    for eid, shape in shapes.items():
        bounds = shape.find(DC+"Bounds")
        demand(bounds is not None, f"Shape lacks bounds: {eid}")
        x,y,w,h = (float(bounds.get(k)) for k in ("x","y","width","height"))
        demand(w > 0 and h > 0, f"Nonpositive shape: {eid}")
        geom[eid] = (x,y,w,h)
    for nid, lid in membership.items():
        x,y,w,h = geom[nid]; lx,ly,lw,lh = geom[lid]
        demand(lx <= x and ly <= y and x+w <= lx+lw and y+h <= ly+lh,
               f"Node geometry outside assigned lane: {nid}")
    for eid, edge in edges.items():
        demand(len(edge.findall(DI+"waypoint")) >= 2, f"Edge lacks routing: {eid}")
    return nodes, membership, ends


def check_archimate(path):
    doc = ET.parse(path).getroot()
    indexed((e for e in doc.iter() if e.get("identifier")), "identifier")
    elements = indexed(doc.findall("./"+A+"elements/"+A+"element"), "identifier")
    relations = indexed(doc.findall("./"+A+"relationships/"+A+"relationship"), "identifier")
    relation_triples = set()
    for rid, r in relations.items():
        source, target = r.get("source"), r.get("target")
        demand(source in elements and target in elements, f"Broken ArchiMate relationship: {rid}")
        triple = (r.get(XSI), source, target)
        demand(triple not in relation_triples, f"Duplicate ArchiMate relationship: {rid}")
        relation_triples.add(triple)
    views = doc.findall("./"+A+"views/"+A+"diagrams/"+A+"view")
    demand(bool(views), "No ArchiMate diagrams")
    displayed = set()
    for v in views:
        view_nodes = indexed(v.findall(A+"node"), "identifier")
        for nid,node in view_nodes.items():
            demand(node.get("elementRef") in elements, f"Unknown diagram element: {nid}")
            displayed.add(node.get("elementRef"))
            demand(int(node.get("w")) > 0 and int(node.get("h")) > 0, f"Invalid node size: {nid}")
        for c in v.findall(A+"connection"):
            rid = c.get("relationshipRef")
            demand(rid in relations, f"Diagram references missing relationship: {rid}")
            source,target = c.get("source"),c.get("target")
            demand(source in view_nodes and target in view_nodes, "Diagram connection missing node")
            demand(view_nodes[source].get("elementRef") == relations[rid].get("source")
                   and view_nodes[target].get("elementRef") == relations[rid].get("target"),
                   f"Diagram connection reverses or contradicts relationship: {rid}")
    demand(displayed == set(elements), "ArchiMate elements missing from all diagrams")
    return elements, relation_triples


def check_c4(path):
    # Recognizes only the simple declaration and relationship conventions
    # used in this repository, not the complete Structurizr DSL grammar.
    dsl = path.read_text(encoding="utf-8")
    decls = re.findall(r'^\s*(\w+)\s*=\s*(person|softwareSystem|container)\s+"([^"]+)"', dsl, re.M)
    names = {key: (kind, name) for key,kind,name in decls}
    demand(len(names) == len(decls) and names, "Duplicate or missing C4 declarations")
    links = set(re.findall(r'^\s*(\w+)\s*->\s*(\w+)\s+"', dsl, re.M))
    for src,tgt in links:
        demand(src in names and tgt in names, f"Broken C4 relationship {src} -> {tgt}")
    # The pack depends on these handoffs even if all four systems still exist.
    for src, tgt in (("relay", "erp"), ("erp", "wms"), ("wms", "erp"), ("bank", "erp")):
        demand((src, tgt) in links, f"Missing C4 handoff: {src} -> {tgt}")
    for view in ("systemLandscape", "systemContext", "container portal"):
        demand(re.search(r'^\s*'+view+r'\s+', dsl, re.M), f"Missing C4 view: {view}")
    return names


def check_pack(pack=PACK):
    pack = Path(pack)
    trace = json.loads((pack/"traceability.json").read_text(encoding="utf-8"))
    nodes, membership, ends = check_bpmn(pack/"order-to-cash.bpmn")
    elements, relations = check_archimate(pack/"order-to-cash.archimate.xml")
    c4 = check_c4(pack/"workspace.dsl")
    def expect_element(eid, kind):
        demand(eid in elements and elements[eid].get(XSI) == kind,
               f"Expected ArchiMate {kind}: {eid}")
    for sid, aid in trace["systems"].items():
        demand(sid in c4 and c4[sid][0] == "softwareSystem", f"Unknown C4 system: {sid}")
        expect_element(aid, "ApplicationComponent")
    for lane, role in trace["roles"].items():
        demand(role["c4"] in c4 and c4[role["c4"]][0] == "person", f"Unknown C4 role: {lane}")
        expect_element(role["archimate"], "BusinessRole")
    demand(set(trace["roles"]) == set(membership.values()), "Role-to-lane coverage mismatch")
    mapped = set()
    arch_mapped = set()
    for step in trace["steps"]:
        nid, aid, lane, sid, svc = (step[k] for k in ("bpmn","archimate","lane","system","service"))
        demand(nid in nodes and local(nodes[nid].tag) in ACTIVITIES
               and nid not in mapped and aid not in arch_mapped, f"Invalid or duplicate mapping: {nid}")
        mapped.add(nid); arch_mapped.add(aid)
        demand(membership[nid] == lane, f"Traceability lane mismatch: {nid}")
        demand(sid in trace["systems"], f"Unknown mapped system: {sid}")
        expect_element(aid, "BusinessProcess"); expect_element(svc, "ApplicationService")
        demand(("Assignment", trace["roles"][lane]["archimate"], aid) in relations,
               f"Role does not own business activity: {nid}")
        demand(("Serving", svc, aid) in relations, f"Application service does not serve activity: {nid}")
        component = trace["systems"][sid]
        functions = {target for kind,src,target in relations
                     if kind == "Assignment" and src == component
                     and elements[target].get(XSI) == "ApplicationFunction"}
        demand(any(("Realization", f, svc) in relations for f in functions),
               f"Service is not realized by mapped system: {nid}")
        demand(("Composition", "am-otc", aid) in relations, f"Missing business decomposition: {nid}")
    demand(mapped == {nid for nid,n in nodes.items() if local(n.tag) in ACTIVITIES},
           "Business activity traceability coverage mismatch")
    outcomes = trace["outcomes"]
    demand({o["bpmn"] for o in outcomes} == ends and len(outcomes) == len(ends), "Outcome coverage mismatch")
    demand([o["bpmn"] for o in outcomes if o["classification"] == "cash-cleared"] == ["b-cash"],
           "Only b-cash represents cash clearance")
    for o in outcomes:
        demand(o["classification"] in {"cash-cleared","exception-handover"}, "Unknown outcome class")
        demand(membership[o["bpmn"]] == o["owner"], f"Outcome owner mismatch: {o['bpmn']}")
    return {"activities": len(mapped), "outcomes": len(ends), "systems": len(trace["systems"]),
            "archimate_elements": len(elements), "archimate_relationships": len(relations)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, default=PACK)
    args = parser.parse_args()
    try:
        result = check_pack(args.pack)
    except (ModelError, ValueError, KeyError, TypeError, ET.ParseError, OSError) as error:
        parser.exit(1, f"Model check failed: {error}\n")
    print(json.dumps(result, indent=2))
    print("Scoped consistency checks passed; not full notation or runtime validation.")
