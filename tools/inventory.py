"""Match symptoms to workshop decisions. Only workshop code supplies observations."""
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[1]
# One lab can support several decisions with different levels of evidence.
# The second field describes the source of the displayed result, not the whole lab.
ROUTES = {
    "orders": ("LAB-001", "Local SQLite run"),
    "pickups": ("LAB-002", "Local SQLite run"),
    "returns": ("LAB-013", "SQLite · simulated minutes"),
    "credits": ("LAB-006", "Recorded MCP run"),
    "reservations": ("LAB-008", "Local SQLite run"),
    "race": ("LAB-003", "Local SQLite run"),
    "release": ("LAB-002", "SQLite · simulated roles"),
    "replay": ("LAB-010", "SQLite · simulated feeds"),
    "retries": ("LAB-007", "Virtual clock"),
    "alerts": ("LAB-001", "SQLite · simulated minutes"),
    "contracts": ("LAB-009", "SQLite · synthetic requests"),
    "access": ("LAB-011", "Offline policy check"),
    "hosting": ("LAB-012", "Local SQLite run"),
    "models": ("LAB-005", "Checked model export"),
    "sensors": ("LAB-004", "Recorded bridge run"),
    "usage": ("LAB-006", "Fictional rates"),
    "observability": ("LAB-006", "Synthetic evaluation"),
    "api": ("LAB-014", "Local mock function"),
    "ems": ("LAB-004", "Plan only"),
}
# Display only. No text from a search, a card or the catalog is executed.
COMMANDS = {
    "release": "python3 tools/workbench.py demo pickups",
    "models": "python3 tools/import_review.py",
    "credits": "python3 -m json.tool labs/ai-observability/credit-run.json",
    "usage": "python3 tools/workbench.py obs cost labs/ai-observability/cost-dated.json",
    "observability": "python3 tools/workbench.py obs evaluate labs/ai-observability/evaluation-fixture.json",
    "api": "python3 -m unittest discover -s labs/technology-api -v",
    "ems": None,
}


# Keep IDs intact. LAB-004 and SKILL-004 lead to different activities.
TOKEN = r"(?:lab|skill|wb)-[0-9]+|[a-z0-9]+"
# Filter the same filler words on both sides of the search. For example, "can"
# in "Who can release an order?" must not count as a prefix of "cancellation".
IGNORE = set("""
    a about after all am an and any are as at be been before both but by can could did do does each
    either for from had has have he her here how i if in into is it may me much my no now of off on one only
    or our over s she should so some still such t than that the their them then there these they this
    those to us was we were what when where which while who whose why will with would you your
""".split())


def phrase(text):
    return " ".join(re.findall(TOKEN, text.lower()))


def words(text):
    return set(phrase(text).split()) - IGNORE


def complete(row, fields):
    return isinstance(row, dict) and all(isinstance(row.get(f), str) and row[f].strip() for f in fields)


def cards(catalog, cases, *, path=ROOT / "factory/inventory.json"):
    """Join reviewable copy to the catalog and reuse the builder's business rules."""
    artifacts = {row["id"]: row for row in catalog}
    result = []
    seen = set()
    for row in json.loads(path.read_text(encoding="utf-8")):
        if not complete(row, ("id", "lab", "skill")):
            raise ValueError("Invalid inventory references")
        key = row["id"]
        if key in seen or key not in ROUTES or ROUTES[key][0] != row["lab"]:
            raise ValueError(f"Invalid inventory route for {key}")
        seen.add(key)
        lab = artifacts.get(row["lab"], {})
        skill = artifacts.get(row["skill"], {})
        if lab.get("type") != "lab" or skill.get("type") != "skill":
            raise ValueError(f"Invalid inventory references for {key}")
        if key in cases:
            case = cases[key]
            if row["lab"] != case["lab"]:
                raise ValueError(f"Wrong builder case for {key}")
            row.update(owner=case["owner"], rule=case["rule"], predict=case["question"])
        fields = ("label", "title", "terms", "topic", "owner", "rule", "predict", "limit", "challenge")
        if (not complete(row, fields)
                or not isinstance(row.get("flow"), list) or len(row["flow"]) != 3
                or any(not isinstance(s, str) or not s.strip() for s in row["flow"])
                or not isinstance(row.get("options"), list) or len(row["options"]) != 2
                or not all(complete(option, ("title", "reason", "check")) for option in row["options"])
                or any(row["options"][0][f] == row["options"][1][f] for f in ("title", "check"))):
            raise ValueError(f"Incomplete inventory decision for {key}")
        for option in row["options"]:
            if "blocks" in option:
                ids = option["blocks"]
                if (key not in cases or not isinstance(ids, list) or not ids
                        or not all(block in cases[key]["options"] for block in ids)
                        or len(ids) != len(set(ids))):
                    raise ValueError(f"Invalid inventory blocks for {key}")
        name = Path(skill["path"]).parent.name
        tokens = words(" ".join((row.pop("terms"), key, row["label"], lab["id"], skill["id"], name)))
        # Keep the displayed text and the search index together. A question
        # pasted in full should recover its source even if the wording changes.
        shown = [row[f] for f in ("label", "title", "predict", "challenge", "owner")]
        shown.extend(option["title"] for option in row["options"])
        row.update(source=lab["path"], skillName=name, skillPath=skill["path"],
                   kind=ROUTES[key][1], terms=sorted(tokens),
                   phrases=[phrase(text) for text in [*shown, name]],
                   mentions=sorted(words(" ".join(shown + row["flow"])) - tokens),
                   command=COMMANDS.get(key, f"python3 tools/workbench.py demo {key}"))
        result.append(row)
    if seen != set(ROUTES):
        raise ValueError("Missing inventory routes — " + ", ".join(sorted(ROUTES.keys() - seen)))
    return result


def weight(item, term):
    """Exact words outrank prefixes. Curated symptoms win within each pair."""
    if term in item["terms"]:
        return 4
    if term in item["mentions"]:
        return 3
    if len(term) < 3:
        return 0
    if any(word.startswith(term) for word in item["terms"]):
        return 2
    return int(any(word.startswith(term) for word in item["mentions"]))


def match(items, query):
    """Keep the offline and terminal searches in step."""
    text = phrase(query)
    exact = [item for item in items if text and text in item["phrases"]]
    if exact:
        return exact
    terms = words(query)
    scored = []
    for item in items:
        score = sum(weight(item, term) for term in terms)
        if score:
            scored.append((score + int(item["id"] in terms), item))
    return [item for _, item in sorted(scored, key=lambda row: -row[0])]


def describe(item):
    lines = [f"{item['label']} · {item['lab']} · {item['kind']} · .workbench/index.html#{item['id']}",
             f"  {item['predict']}",
             f"  {item['owner']} · ${item['skillName']} · {item['source']}",
             f"  {item['limit']}"]
    if item["command"]:
        lines.append("  " + item["command"])
    return "\n".join(lines)


def observations(cases, runs, sensors, models):
    """Read the same runs the workshop displays, including any supplied sensor recording."""
    orders = cases["orders"]["demo"]["raw"]
    pickup = cases["pickups"]["demo"]["raw"]
    release = pickup["release"]
    returns = cases["returns"]["demo"]["raw"]["paths"]
    credits = runs["credits"]["cases"]
    lost = next(step for step in runs["reservations"]["runs"]["saga"] if step["result"] == "reply lost")
    race = runs["race"]["cases"]
    events = runs["replay"]["feeds"]["events"]
    retries = runs["retries"][0]["runs"]
    alarms = runs["alerts"]["scenarios"]["late"]["runs"]

    def opening(clock):
        return next(e["minute"] for e in alarms[clock]["changes"] if e["state"] == "open")

    contracts = runs["contracts"]["replay"]
    refusal = next(row for row in runs["access"]["runs"]
                   if (row["case"], row["action"], row["order"]) == ("wide", "release", "R17"))
    revisions = runs["hosting"]["sqlite"]["rows"]
    process = models["bpmn"]
    handoff = next(name for key, name, _, _ in process["outcomes"] if key == "b-exception")
    bridge = sensors["bridge"]
    early, retry = (bridge["cases"][case] for case in ("early", "lost"))
    reading = bridge["reading"]["id"]
    costs = runs["usage"]["overall"]
    total = "unknown" if costs["estimated_total"] is None else "$" + costs["estimated_total"]
    quality = {case["case"]: case for case in runs["observability"]["quality"]["workflows"]["A"]["cases"]}
    response = runpy.run_path(str(ROOT / "labs/technology-api/server.py"))["response"]
    health, found, absent = (response(path) for path in ("/health", "/orders/1001", "/orders/9999"))
    return {
        "orders": (f"The direct path left {orders['direct']['confirmations_after_recovery']} confirmations. "
                   f"The relay made {orders['reliable']['delivery_attempts']} attempts. "
                   f"Saved confirmations after recovery — {orders['reliable']['confirmations_after_recovery']}."),
        "pickups": (f"The first comparison found {', '.join(pickup['before']['missing'])} missing. "
                    f"After restart, {pickup['restart']['correct']} records matched. "
                    f"Open disputes — {', '.join(pickup['restart']['exceptions'])}."),
        "returns": (f"The relay saved {len(returns['relay']['entries'])} credits by minute "
                    f"{max(r['minute'] for r in returns['relay']['entries'])}. The scan saved "
                    f"{len(returns['scan']['entries'])} by minute {max(r['minute'] for r in returns['scan']['entries'])}."),
        "credits": (f"At timeout, ledger A held {credits['before'][0]['credits']} credits and ledger B held "
                    f"{credits['after'][0]['credits']}. After retry, A showed its first write at minute "
                    f"{credits['before'][-1]['saved_minute']}. B kept its original minute, "
                    f"{credits['after'][-1]['saved_minute']}."),
        "reservations": (f"At the lost reply the ledger showed {lost['refunds']} refund, "
                         f"€{lost['outstanding_cents']/100:g} owed and {lost['available']} free units. "
                         f"The case still belonged to the {lost['owner']}."),
        "race": (f"Reading first saved {len(race['equal']['plain']['saved'])} tasks for the same request. "
                 f"The guarded insert saved {len(race['equal']['guarded']['saved'])}. With different "
                 f"quantities the two outcomes were {' and '.join(sorted(race['different']['guarded']['results']))}."),
        "release": (f"Picker approval was {release['steps'][1]['result']}. "
                    f"The {release['history']['approved_by'].lower()} approved {release['history']['expected']} box. "
                    f"Releases after the restart and retry — {release['steps'][-1]['count']}."),
        "replay": (f"The old event reader held {', '.join(events['old']['held'])}. "
                   f"After decoding both versions, the list supplied {', '.join(events['mixed']['backfill'])}. "
                   f"Additional repairs on repeat — {len(events['restart']['backfill'])}."),
        "retries": (f"Immediate retries made {retries['immediate']['requests']} calls. "
                    f"The circuit breaker made {retries['breaker']['requests']} and finished "
                    f"at second {retries['breaker']['all_saved_s']}."),
        "alerts": (f"The commit clock opened the incident at minute {opening('commit')}, "
                   f"the saved scan at {opening('seen')} and the restarted in-memory watch at {opening('memory')}."),
        "contracts": (f"The first request returned {contracts[0]['status']}. The queued repeat got "
                      f"{contracts[1]['status']}, with {contracts[1]['orders']} order and "
                      f"{contracts[1]['pending']} pending intent still saved."),
        "access": (f"Sales with both scopes stopped at the {refusal['decision']} check for R17. "
                   f"Release writes — {refusal['writes']}. The order stayed {refusal['after']}."),
        "hosting": (f"SQLite classified A’s retry as {revisions[2]['result']} and B’s edit as "
                    f"{revisions[3]['result']}. Revisions after refresh and save — "
                    f"{len(revisions[4]['history'])}. Revisions with empty storage — {len(revisions[-1]['history'])}."),
        "models": (f"The checked BPMN export has {process['flows']} flows. The unpaid branch ends at "
                   f"“{handoff}”. Swapping just the labels changes the destination without changing the count."),
        "sensors": (f"Kafka copies of {reading} after the early reply — {early['kafka'].count(reading)}. "
                    f"After a lost reply — {retry['kafka'].count(reading)}. "
                    f"Saved rows for that ID on retry — {sum(row[0] == reading for row in retry['rows'])}."),
        "usage": (f"{costs['known_calls']} of {costs['calls']} calls have prices. "
                  f"Known subtotal — ${costs['known_subtotal']} USD. Full total — {total}."),
        "observability": (f"C2 {quality['C2']['execution']}. Checks that disagreed with the expected answer "
                          f"— {', '.join(k for k,v in quality['C2']['checks'].items() if v == 'mismatch') or 'none'}. "
                          f"C3 had an execution {quality['C3']['execution']}. Its verdict was {quality['C3']['verdict']}."),
        "api": (f"Health returned {health[0]}. Order 1001 returned {found[0]} with status {found[1]['status']}. "
                f"Order 9999 returned {absent[0]} with {absent[1]['error']}."),
        "ems": None,
    }
