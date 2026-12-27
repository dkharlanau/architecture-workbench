"""The offline decision inventory must point to real cases and respect evidence boundaries."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from tools import inventory
from tools.workshop import ROOT, backlog, library, ranked, render, sensor_runs, skill_bytes


class InventoryTests(unittest.TestCase):
    def find(self, *query):
        return subprocess.check_output(
            [sys.executable, "-B", "tools/workbench.py", "find", *query], cwd=ROOT, text=True)

    def test_find_routes_a_business_symptom_to_a_demo_and_skill(self):
        result = self.find("no", "receipt")
        self.assertIn("index.html#orders", result)
        self.assertIn("python3 tools/workbench.py demo orders", result)
        self.assertIn("$workbench-compose", result)
        self.assertIn("LAB-001", result)
        self.assertIn("inbox", result)

    def test_ems_is_a_plan_even_though_the_sensor_lab_has_been_tested(self):
        result = self.find("TIBCO EMS")
        self.assertIn("index.html#ems", result)
        self.assertIn("Plan only", result)
        self.assertIn("WB-115", result)
        self.assertIn("$workbench-grow", result)
        self.assertNotIn("demo sensors", result)
        self.assertNotIn("[tested]", result)

    def test_find_preserves_catalog_search_and_unknowns(self):
        self.assertIn("PAT-001", self.find("transactional outbox"))
        self.assertIn("No matching symptom", self.find("zqxj"))

    def test_inventory_links_all_labs_to_existing_lessons(self):
        catalog, _, cases = library()
        items = inventory.cards(catalog, cases)
        self.assertEqual({item["lab"] for item in items}, {a["id"] for a in catalog if a["type"] == "lab"})
        lessons = skill_bytes()
        self.assertEqual({item["skillName"] for item in items}, set(lessons))
        for item in items:
            with self.subTest(item=item["id"]):
                self.assertIn(item["skillName"], lessons)
                self.assertTrue((ROOT / item["source"]).is_file())
                self.assertTrue((ROOT / ".agents" / item["skillPath"]).samefile(ROOT / item["skillPath"]))
                self.assertEqual(item["command"] is None, item["id"] == "ems")
                if item["id"] in cases:
                    case = cases[item["id"]]
                    for key in ("rule", "owner", "lab"):
                        self.assertEqual(case[key], item[key])
                    self.assertEqual(item["predict"], case["question"])

    def test_bad_links_missing_checks_and_duplicate_routes_fail_the_build(self):
        catalog, _, cases = library()
        copy = json.loads((ROOT / "factory/inventory.json").read_text())
        with TemporaryDirectory() as folder:
            path = Path(folder) / "cases.json"
            for problem in ("unknown", "lab", "skill", "missing", "option", "duplicate", "check", "blocks"):
                records = deepcopy(copy)
                row = records[0]
                if problem == "unknown":
                    row["id"] = "unregistered"
                if problem == "lab":
                    row["lab"] = "LAB-002"
                if problem == "skill":
                    row["skill"] = "PAT-001"
                if problem == "missing":
                    records.pop()
                if problem == "option":
                    row["options"][1] = "no check"
                if problem == "duplicate":
                    records.append(row)
                if problem == "check":
                    row["options"][1]["check"] = row["options"][0]["check"]
                if problem == "blocks":
                    row["options"][0]["blocks"] = ["PAT-999"]
                path.write_text(json.dumps(records))
                with self.subTest(problem=problem), self.assertRaisesRegex(ValueError, "inventory"):
                    inventory.cards(catalog, cases, path=path)

    def test_search_distinguishes_cases_with_shared_terms_or_ids(self):
        catalog, _, cases = library()
        items = inventory.cards(catalog, cases)
        for query, expected in [
            ("a till upgrade broke yesterday’s orders", "contracts"), ("old client required field", "contracts"),
            ("api upgrade", "contracts"), ("sensor replay", "sensors"), ("lost alert", "alerts"),
            ("who can release an order", "access"), ("EMS missing message", "ems"),
            ("mcp timeout credit retry", "credits"), ("late return credit deadline", "returns"),
            ("missing pickup", "pickups"), ("replay changed event", "replay"), ("release P3", "release"),
            ("cancelled stock", "reservations"), ("no refund", "returns"), ("shared stale draft", "hosting"),
            ("two workers", "race"), ("late alert", "alerts"), ("access denied", "access"),
            ("health check 404", "api"), ("agent diagnosis", "observability"), ("model cost", "usage"),
            ("BPMN import", "models"), ("greenhouse", "sensors"), ("outage retries", "retries"),
            ("WB-115", "ems"), ("no recei", "orders"),
        ]:
            with self.subTest(query=query):
                self.assertEqual(inventory.match(items, query)[0]["id"], expected)
        for query in ("no", "no network", "zzzz", "", "</script>"):
            self.assertFalse(inventory.match(items, query))
        for query, field in (("LAB-004", "lab"), ("SKILL-004", "skill")):
            matches = inventory.match(items, query)
            self.assertEqual(len(matches), 2)
            self.assertTrue(all(item[field] == query for item in matches))

    def test_a_question_from_the_screen_returns_the_right_case(self):
        catalog, _, cases = library()
        items = inventory.cards(catalog, cases)
        for item in items:
            for field in ("label", "title", "predict", "challenge"):
                with self.subTest(case=item["id"], field=field):
                    query = item[field].upper().replace("’", "'").rstrip("?")
                    self.assertEqual([i["id"] for i in inventory.match(items, query)], [item["id"]])
        self.assertIn("index.html#alerts", self.find("Whose five minutes are we counting?").splitlines()[0])

    def test_remembered_fragments_and_conflicting_symptoms(self):
        catalog, _, cases = library()
        items = inventory.cards(catalog, cases)
        for query, key in [
            ("Which copy can the team trust?", "hosting"),
            ("one row is absent from the pickup manifest", "pickups"),
            ("two items came back but only one was credited on time", "returns"),
            ("four calls and only three prices", "usage"), ("first scan after the order commits", "alerts"),
            ("chart blank sensor receipt", "sensors"), ("carrier refused and refund reply lost", "reservations"),
            ("frozen list", "replay"), ("clock after restart", "alerts"), ("minutes are we counting", "alerts"),
            ("who can release an order", "access"), ("what if the reader skips an approval", "replay"),
        ]:
            with self.subTest(query=query):
                self.assertEqual(inventory.match(items, query)[0]["id"], key)
        self.assertFalse(inventory.match(items, "What can I do?"))
        broad = {row["id"] for row in inventory.match(items, "lost reply")}
        self.assertTrue({"credits", "reservations", "returns", "orders"} <= broad)
        for item in items:
            hits = inventory.match(items, "$" + item["skillName"])
            expected = {row["id"] for row in items if row["skill"] == item["skill"]}
            self.assertEqual({row["id"] for row in hits}, expected)

    def test_rendered_observations_use_the_selected_build(self):
        _, blocks, cases = library()
        recordings = sensor_runs()
        # The supplied recording has one extra marker and one extra copy of the reading.
        recordings["bridge"]["cases"]["lost"]["kafka"].extend(["control-43", "evt-42"])
        with TemporaryDirectory() as folder:
            output = Path(folder)
            render(blocks, cases, ranked(backlog(), output), output, recordings=recordings, run_id="example")
            html = (output / "index.html").read_text()
            self.assertIn('data-start="inventory"', html)
            self.assertNotIn("/*INVENTORY", html)
            data, _ = json.JSONDecoder().raw_decode(html.split("const data = ", 1)[1])
            items = {item["id"]: item for item in data["inventory"]}
            self.assertIsNone(items["ems"]["result"])
            self.assertEqual([k for k, v in items.items() if not v["result"]], ["ems"])
            self.assertIn("lost reply — 3", items["sensors"]["result"])
            self.assertIn("supplied run", items["sensors"]["limit"])
            self.assertNotIn("supplied run", items["ems"]["limit"])
            self.assertIn("minute 10", items["returns"]["result"])
            self.assertIn("201", items["contracts"]["result"])
            self.assertIn("422", items["contracts"]["result"])
            self.assertIn("404", items["api"]["result"])
            self.assertIn(data["usage"]["overall"]["known_subtotal"], items["usage"]["result"])
            self.assertIn("unknown", items["usage"]["result"])
            self.assertNotIn('data-start="inventory"', (output / "workbench-embed.html").read_text())
