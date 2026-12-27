"""Build the offline workshop from the catalog, case assumptions and fresh lab runs."""
from base64 import b64encode
from itertools import combinations
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / ".workbench"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def library():
    catalog = read_json(ROOT / "catalog.json")["artifacts"]
    blocks = {a["id"]: a["block"] for a in catalog if "block" in a}
    return catalog, blocks, read_json(ROOT / "factory/cases.json")


def search(catalog, query):
    terms = set(re.findall(r"[a-z0-9]+", query.lower()))
    terms -= {"a", "an", "at", "and", "for", "is", "in", "of", "no", "on", "the", "to", "with"}
    matches = []
    for item in catalog:
        words = item["business_symptom"] + " " + item.get("block", {}).get("name", "")
        score = len(terms.intersection(re.findall(r"[a-z0-9]+", words.lower())))
        if score:
            matches.append((score, item))
    return [item for _, item in sorted(matches, key=lambda match: -match[0])]


def compose(case, blocks, chosen):
    """Resolve prerequisites in any selection order. Never assume a missing input."""
    if len(chosen) != len(set(chosen)):
        raise ValueError("Choose each block once.")
    unknown = set(chosen) - blocks.keys()
    if unknown:
        raise ValueError("Unknown blocks " + ", ".join(sorted(unknown)))
    facts = set(case["inputs"])
    pending = sorted(chosen)
    chain = []
    while pending:
        ready = next((key for key in pending if set(blocks[key]["needs"]) <= facts), None)
        if not ready:
            break
        pending.remove(ready)
        chain.append(ready)
        facts.update(blocks[ready]["gives"])
    gaps = [f"{blocks[k]['name']} needs " + ", ".join(sorted(set(blocks[k]["needs"]) - facts))
            for k in pending]
    gaps.extend("Missing goal — " + goal for goal in case["goals"] if goal not in facts)
    plan = {"chain": chain, "gaps": gaps, "reference": set(chosen) == set(case["blocks"])}
    if "clock" in case:
        clock = case["clock"]
        due, work = clock["due"], clock["processing"]
        starts = clock["starts"]
        if any(type(n) is not int or n < 0 for n in (due, work, *starts.values())):
            raise ValueError("Use whole nonnegative minutes for the case clock.")
        # A single batch. Parallel paths give an optimistic first finish only.
        available = [starts[key] for key in chain if key in starts]
        timing = f"Due at minute {due} after approval. "
        if not gaps:
            if not available:
                gaps.append("No start time for the selected delivery path")
            else:
                first = min(available)
                finish = first + work
                timing += f"Earliest credit at minute {finish} (start {first} + processing {work}). "
                if finish > due:
                    late = finish - due
                    gaps.append(f"Credit is {late} minute{'s' if late != 1 else ''} late")
                if len(available) > 1:
                    timing += "This assumes independent paths with no extra load. "
        timing += (f"Start by minute {due - work}." if due >= work
                   else "Processing alone exceeds the time available.")
        plan["timing"] = timing
        plan["recorded"] = case["lab"] == "LAB-013" and set(chosen) in (
            {"PAT-001", "PAT-002"}, {"PAT-003", "PAT-002"})
    return plan


def decision(case, blocks, selected):
    plan = compose(case, blocks, selected)
    lines = ["# " + case["title"], "", "**Draft decision · " + case["owner"] + "**", "",
             case["symptom"], "", "## Business rule", "", case["rule"], "",
             "Available inputs — " + ", ".join(case["inputs"]) + ".", "",
             "## Options", "", case["baseline"], "", case["alternative"], "",
             "## Proposed design" if not plan["gaps"] else "## Incomplete design", ""]
    for index, key in enumerate(plan["chain"], 1):
        b = blocks[key]
        lines.append(f"{index}. **{b['name']} ({key})** — {b['action']} {b['cost']}")
    if plan["gaps"]:
        lines += ["", *("- " + gap for gap in plan["gaps"])]
    if "timing" in plan:
        lines += ["", "## Simulated deadline", "", plan["timing"],
                  "", "Use the return ID as the key. Check two returns for one order, "
                  "a lost reply and a repeat with a changed amount."]
    lines += ["", "## Checks before acceptance", "", "- Verify the business rule after a failure and a restart."]
    lines.extend("- " + blocks[key]["check"] for key in sorted(selected))
    lines += ["", "## Evidence and limits", ""]
    if plan.get("recorded"):
        lines.append("LAB-013 checks this pair in SQLite. Compare the first saved minute with "
                     "the selected deadline. Changing the deadline only reinterprets the run.")
    elif plan["reference"]:
        lines.append(f"See {case['lab']} for a sequential SQLite example of this combination.")
    else:
        lines.append("This combination has no matching lab run. Test it before relying on it.")
    lines += ["", case["open"], "", "## When to reconsider", "", case["trigger"]]
    return "\n".join(lines) + "\n"


def backlog(path=ROOT / "BACKLOG.md"):
    text = path.read_text(encoding="utf-8")
    tasks = []
    for section in re.split(r"^## ", text, flags=re.M)[1:]:
        header, _, body = section.partition("\n")
        match = re.fullmatch(r"(WB-\d{3,}) · (P[012]) · (.+)", header)
        if not match or "**Owner**" not in body or "**Done when**" not in body:
            raise ValueError(f"Invalid backlog item {header}")
        key, priority, title = match.groups()
        tasks.append({"id": key, "priority": priority, "title": title, "brief": body.strip()})
    if not tasks or len({task["id"] for task in tasks}) != len(tasks):
        raise ValueError("Backlog must contain unique open tasks.")
    return tasks


def ranked(tasks, output=OUTPUT):
    path = output / "votes.txt"
    votes = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    rows = [dict(row, votes=votes.count(row["id"])) for row in tasks]
    return sorted(rows, key=lambda row: (row["priority"], -row["votes"]))


def vote(key, tasks, output=OUTPUT):
    if key not in {task["id"] for task in tasks}:
        raise ValueError("Choose an open backlog ID.")
    output.mkdir(parents=True, exist_ok=True)
    with (output / "votes.txt").open("a", encoding="utf-8") as file:
        file.write(key + "\n")


def brief(task):
    return (f"# {task['id']} · {task['title']}\n\n"
            f"{task['priority']} · {task['votes']} local votes. This is a suggestion.\n\n"
            + re.sub(r"\]\((?!https?://)", "](../", task["brief"]) +
            "\n\nUse the [growth skill](../skills/workbench-grow/SKILL.md) for one change. "
            "Keep the old evidence, add a failing example and verify the fix.\n")


def _run(lab, *args):
    simulate = runpy.run_path(str(ROOT / "labs" / lab / "lab.py"))["simulate"]
    with TemporaryDirectory() as folder:
        return simulate(Path(folder), *args)


def worker_race():
    return _run("worker-race")


def reservations():
    return _run("reservation-recovery")


def contracts():
    return _run("order-contracts")


def hosting(**inputs):
    _, blocks, cases = library()
    def draft(selected):
        return decision(cases["orders"], blocks, selected)
    with TemporaryDirectory() as folder:
        lab = runpy.run_path(str(ROOT / "labs/shared-sessions/lab.py"))
        return lab["simulate"](Path(folder), draft, **inputs)


def alert_runs():
    return json.loads(subprocess.check_output([
        sys.executable, "-B", str(ROOT / "labs/order-confirmation/alerts.py")
    ], text=True))


def order_access():
    return _run("order-access")


def event_replay():
    return _run("event-replay")


def retry_lab():
    return runpy.run_path(str(ROOT / "labs/retry-policy/lab.py"))


def orders():
    direct = _run("order-confirmation", False)
    reliable = _run("order-confirmation", True)
    watch = json.loads(subprocess.check_output([
        sys.executable, "-B", str(ROOT / "labs/order-confirmation/overdue.py")
    ], text=True))
    return {
        "raw": {"direct": direct, "reliable": reliable, "watch": watch},
        "columns": ["Observation", "Direct call", "With blocks"],
        "rows": [[name, direct[key], reliable[key]] for name, key in [
            ("Saved orders", "orders"), ("Before recovery", "confirmations_before_recovery"),
            ("Delivery attempts", "delivery_attempts"),
            ("Recorded confirmations", "confirmations_after_recovery")]],
        "steps": [
            ["Save the order", "The order commits. A crash stops the direct notification before it starts."],
            ["Retry the order", "The same ID returns the existing order. The direct path has no pending work."],
            ["Lose the reply", "The relay sends the saved intent. The receiver saves the confirmation. Its reply is lost."],
            ["Deliver again", "The relay tries again. The receiver recognises the ID and keeps one confirmation."]]
    }


def pickups():
    result = _run("pickup-recovery")
    before, after = result["before"], result["restart"]
    return {
        "raw": result,
        "columns": ["Observation", "Before check", "After restart"],
        "rows": [[name, fn(before), fn(after)] for name, fn in [
            ("Correct records", lambda s: s["correct"]),
            ("Missing pickups", lambda s: len(s["missing"])),
            ("Disputed quantities", lambda s: len(s["conflicts"])),
            ("Assigned disputes", lambda s: len(s["exceptions"]))]],
        "steps": [
            ["Read the batch", "The approved list has P1, P2 and P3. P1 arrives twice. Its stable ID keeps one record."],
            ["Find the gap", "P2 never arrived. Compare the approved list with the register and restore four boxes on P2."],
            ["Keep the dispute", "P3 shows nine boxes. The approved list shows one. Record both values for the warehouse lead."],
            ["Restart and check", "Compare again. P2 stays correct. P3 still needs a decision. No box has moved."]]
    }


def returns():
    clock = read_json(ROOT / "factory/cases.json")["returns"]["clock"]
    raw = _run("return-deadline", clock)
    relay, scan = (raw["paths"][key] for key in ("relay", "scan"))
    return {
        "raw": raw,
        "columns": ["Observation", "Relay", "Scan"],
        "rows": [[title, measure(relay), measure(scan)] for title, measure in [
            ("Batch start", lambda path: path["started"]),
            ("Last credit minute", lambda path: max(row["minute"] for row in path["entries"])),
            ("Final credits", lambda path: len(path["entries"])),
            ("Total cents", lambda path: path["cents"]),
            ("On time", lambda path: path["on_time"])]],
        "steps": [
            ["Approve R1 and R2", "Order O7 has two returns for 1,200 and 800 cents. Both approvals commit at minute zero. The process stops before sending either credit."],
            ["Find the work", "The relay reopens two saved intents. The comparison waits for the next scan and finds two approved returns missing from the ledger."],
            ["Lose the reply", "Each path runs separately. Its batch takes two minutes. After the credits commit, the sender loses the reply and repeats the batch."],
            ["Check the ledger", "The receiver reopens its ledger. The same return IDs keep their first saved times. A changed amount for R2 is a conflict. Which entries count by the deadline?"]]
    }


# Only named, local simulations can run. A catalog entry never supplies a command.
DEMOS = {"LAB-001": orders, "LAB-002": pickups, "LAB-013": returns}


def questions(data, blocks):
    """Turn removed blocks and alternative chains into review prompts."""
    lines = ["# Questions from the latest build", "",
             "These are automatic design exercises. Test any proposed change separately.", ""]
    used = set()
    for key, case in data.items():
        lines += ["## " + case["title"], ""]
        used.update(case["blocks"])
        if "clock" in case:
            lines += [case["challenge"], "",
                      "Try the same comparison at minutes 5 and 10. Explain why the answer changes.", "",
                      f"`python3 tools/workbench.py compose {key} PAT-003 PAT-002 --due 10`", ""]
        for block in case["blocks"]:
            reduced = set(case["blocks"]) - {block}
            plan = case["plans"][",".join(sorted(reduced))]
            result = ". ".join(plan["gaps"]) or "All goals still fit. Check whether this block is needed"
            lines.append(f"- Remove **{blocks[block]['name']}**. {result}.")
        for plan in case["plans"].values():
            if not plan["gaps"] and not set(case["blocks"]) <= set(plan["chain"]):
                ids = " ".join(plan["chain"])
                lines += ["", "An alternative meets the listed inputs and goals. "
                          "Which failure would you test first?", "",
                          f"`python3 tools/workbench.py compose {key} {ids}`"]
                break
        lines += [""]
    for block in sorted(blocks.keys() - used):
        lines.append(f"- {block} has no workshop case. Which problem would justify a demo?")
    return "\n".join(lines) + "\n"


def build_plans(case, blocks):
    plans = {}
    for count in range(len(case["options"]) + 1):
        for ids in combinations(sorted(case["options"]), count):
            plans[",".join(ids)] = dict(compose(case, blocks, ids), adr=decision(case, blocks, ids))
    return plans


def build_case(case, blocks):
    # A short list keeps the browser exercise focused. The CLI can use the full catalog.
    options = case["options"]
    if len(options) > 6 or len(set(options)) != len(options) or not set(case["blocks"]) <= set(options):
        raise ValueError("Choose up to six distinct options including the reference blocks.")
    if compose(case, blocks, case["blocks"])["gaps"]:
        raise ValueError(f"Unmet goals in {case['title']}")
    result = dict(case, plans=build_plans(case, blocks), demo=DEMOS[case["lab"]]())
    if "clock" in case:
        result["deadlines"] = {due: build_plans(dict(case, clock=dict(case["clock"], due=due)), blocks)
                               for due in sorted({2, 3, 5, 9, 10, 12, case["clock"]["due"]})}
    return result


def defence_material():
    return read_json(ROOT / "exercises/decision-defence/exercise.json")


def sensor_runs():
    base = ROOT / "labs/sensor-handoff/evidence"
    return {name: read_json(base / f"{name}.json")
            for name in ("bridge", "kafka", "rabbitmq", "hivemq")}


def section_map():
    intro = (ROOT / "skills/BYTES.md").read_text(encoding="utf-8").split("\n## ", 1)[0]
    return intro.split("\n### ", 1)[1].split("\n### ")


def skill_bytes():
    lessons = {}
    for section in (ROOT / "skills/BYTES.md").read_text(encoding="utf-8").split("\n## ")[1:]:
        name, *fields = section.strip().split("\n### ")
        lessons[name.strip()] = dict(field.strip().split("\n", 1) for field in fields)
    return lessons


def model_material(imports=None):
    if __package__:
        from .import_review import EVIDENCE, PACK, review
    else:
        from import_review import EVIDENCE, PACK, review
    folder = imports or EVIDENCE
    report = review(folder)
    report["origin"] = folder.name if imports else "Reference run"
    report["files"] = {path.name:path.read_text(encoding="utf-8") for path in
                       [PACK/"workspace.dsl", PACK/"order-to-cash.bpmn", PACK/"order-to-cash.archimate.xml",
                        folder/"workspace.json", folder/"export.bpmn", folder/"export.xml"]}
    report["images"] = {name:"data:image/png;base64,"+b64encode((folder/(name+".png")).read_bytes()).decode("ascii")
                        for name in ("process", *report["archi"]["views"])}
    return report


def render(blocks, cases, tasks, output=OUTPUT, *, recordings=None, run_id=None, imports=None,
           local_observability=None):
    if __package__:
        from . import inventory
        from .obs_cost import report as cost_report
        from .obs_eval import evaluate as evaluate_observability
    else:
        import inventory
        from obs_cost import report as cost_report
        from obs_eval import evaluate as evaluate_observability
    for key in cases:
        if not re.fullmatch(r"[a-z][a-z0-9-]*", key) or key in {"next", "questions"}:
            raise ValueError(f"Invalid case name {key}")
    data = {key: build_case(case, blocks) for key, case in cases.items()}
    simulate = retry_lab()["simulate"]
    runs = {
        "race": worker_race(),
        "retries": [simulate(outage, deadline) for outage, deadline in ((5, 8), (1, 2), (9, 8), (0, 8))],
        "reservations": reservations(),
        "contracts": contracts(),
        "replay": event_replay(),
        "access": order_access(),
        "alerts": alert_runs(),
        "hosting": hosting(),
        "credits": read_json(ROOT / "labs/ai-observability/credit-run.json"),
        "usage": cost_report(read_json(ROOT / "labs/ai-observability/cost-dated.json")),
    }
    runs["observability"] = {
        "synthetic": True,
        "mcp": runs["credits"],
        "usage": runs["usage"],
        "quality": evaluate_observability(read_json(ROOT / "labs/ai-observability/evaluation-fixture.json")),
        "production": {"sessions": None, "tasks": None, "successful_tasks": None,
                       "cost": None, "backend_verified": None},
        "local": local_observability,
    }
    models = model_material(imports)
    sensors = recordings if recordings is not None else sensor_runs()
    cards = inventory.cards(read_json(ROOT / "catalog.json")["artifacts"], cases)
    results = inventory.observations(data, runs, sensors, models)
    for card in cards:
        card["result"] = results[card["id"]]
        if ((card["id"] == "sensors" and recordings is not None)
                or (card["id"] == "models" and imports is not None)):
            card["limit"] += " This page uses a supplied run. The command displays the repository reference."
    payload = json.dumps({**runs,
                          "inventory": cards,
                          "inventoryToken": inventory.TOKEN,
                          "inventoryIgnore": sorted(inventory.IGNORE),
                          "models": models, "map": section_map(), "runId": run_id,
                          "sensors": sensors,
                          "bytes": skill_bytes(), "defence": defence_material(),
                          "cases": data, "blocks": blocks,
                          "messaging": read_json(ROOT / "factory/messaging.json")}, ensure_ascii=False).replace("<", "\\u003c")
    template = (ROOT / "tools/studio.html").read_text(encoding="utf-8")
    if local_observability is not None:
        policy = ("<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; "
                  "img-src data:; font-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                  "connect-src 'none'; base-uri 'none'; form-action 'none'\">"
                  "<meta name=\"referrer\" content=\"no-referrer\">")
        template = template.replace("</head>", policy + "</head>", 1)
    assets = ROOT / "tools/assets"
    for token, filename in (("SITE_LOGO", "logo-d.svg"), ("INTER_FONT", "inter.woff2"),
                            ("SERIF_FONT", "source-serif-4.woff2")):
        template = template.replace(token, b64encode((assets / filename).read_bytes()).decode("ascii"))
    licenses = "\n".join(path.read_text(encoding="utf-8") for path in sorted(assets.glob("*-LICENSE.txt")))
    template = template.replace("</head>", "<!--\n" + licenses + "\n-->\n</head>")
    template = template.replace("/*INVENTORY_STYLE*/", (ROOT / "tools/inventory.css").read_text(encoding="utf-8"))
    template = template.replace("/*DEFENCE_SCRIPT*/", (ROOT / "tools/defence.js").read_text(encoding="utf-8"))
    for script in ("lessons", "models", "retries", "reservations", "contracts", "replay", "access", "alerts", "hosting", "credits", "usage", "observability", "inventory"):
        template = template.replace(f"/*{script.upper()}*/", (ROOT / f"tools/{script}.js").read_text(encoding="utf-8"))
    html = template.replace("/*WORKSHOP_DATA*/", payload)
    output.mkdir(parents=True, exist_ok=True)
    (output / "index.html").write_text(
        html.replace("<body>", '<body data-start="inventory">', 1), encoding="utf-8")
    (output / "pickup-demo.html").write_text(
        html.replace("<body>", '<body data-start="pickup">', 1), encoding="utf-8")
    (output / "race-demo.html").write_text(
        html.replace("<body>", '<body data-start="race">', 1), encoding="utf-8")
    for start in ("returns", "credits", "usage", "observability", "defence", "examples", "sensors", "skills", "models", "retries", "reservations", "contracts", "replay", "access", "alerts", "hosting"):
        (output / f"{start}.html").write_text(
            html.replace("<body>", f'<body data-start="{start}">', 1), encoding="utf-8")
    for name, report in runs.items():
        (output / f"{name}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    # Independent iframe entry point for a parent page that owns global navigation.
    embedded = re.sub(r'<div class="site">.*?<nav aria-label="Workshop">', '<nav aria-label="Workshop">',
                      html, count=1, flags=re.S)
    (output / "workbench-embed.html").write_text(embedded, encoding="utf-8")
    (output / "next.md").write_text(brief(tasks[0]), encoding="utf-8")
    (output / "questions.md").write_text(questions(data, blocks), encoding="utf-8")
    for key, case in data.items():
        (output / f"{key}.md").write_text(decision(case, blocks, case["blocks"]), encoding="utf-8")
        (output / f"{key}.json").write_text(json.dumps(case["demo"]["raw"], indent=2) + "\n",
                                           encoding="utf-8")
