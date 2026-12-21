from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
import subprocess
import sys
import unittest

from tools.check_catalog import validate
from tools.workshop import (ROOT, backlog, build_case, compose, decision,
                            library, ranked, render, search, vote)


class WorkshopTests(unittest.TestCase):
    def setUp(self):
        self.catalog, self.blocks, self.cases = library()
        self.orders = self.cases["orders"]
        self.pickups = self.cases["pickups"]

    def test_search_starts_with_symptom(self):
        self.assertEqual(search(self.catalog, "missing pickup")[0]["id"], "LAB-002")
        self.assertEqual(search(self.catalog, "no-such-word-xyz"), [])

    def test_reference_designs_match_experiments(self):
        # Changing a reference design requires a matching lab and a review of this mapping.
        self.assertEqual((self.orders["lab"], set(self.orders["blocks"])),
                         ("LAB-001", {"PAT-001", "PAT-002"}))
        self.assertEqual((self.pickups["lab"], set(self.pickups["blocks"])),
                         ("LAB-002", {"PAT-002", "PAT-003", "PAT-004"}))
        self.assertEqual((self.cases["returns"]["lab"], set(self.cases["returns"]["blocks"])),
                         ("LAB-013", {"PAT-001", "PAT-002"}))
        labs = {item["id"] for item in self.catalog if item["type"] == "lab"
                and item["maturity"] == "tested"}
        for case in self.cases.values():
            self.assertIn(case["lab"], labs)
            designs = build_case(case, self.blocks)["plans"]
            self.assertEqual(len(designs), 2 ** len(case["options"]))
            self.assertEqual(sum(p["reference"] for p in designs.values()), 1)
            for plan in designs.values():
                if plan["reference"]:
                    self.assertFalse(plan["gaps"])

    def test_removing_each_required_block_exposes_a_gap(self):
        for case in self.cases.values():
            for block in case["blocks"]:
                remaining = set(case["blocks"]) - {block}
                self.assertTrue(compose(case, self.blocks, remaining)["gaps"])

    def test_inputs_alone_cannot_reject_a_late_credit(self):
        case = self.cases["returns"]
        selected = ["PAT-002", "PAT-003"]
        without_clock = dict(case)
        del without_clock["clock"]
        self.assertFalse(compose(without_clock, self.blocks, selected)["gaps"])
        plan = compose(case, self.blocks, selected)
        self.assertEqual(plan["chain"], ["PAT-003", "PAT-002"])
        self.assertEqual(len(plan["gaps"]), 1)
        self.assertIn("5 minutes late", plan["gaps"][0])
        self.assertIn("minute 10", plan["timing"])
        self.assertIn("minute 3", plan["timing"])

    def test_return_decisions_follow_saved_minutes_for_both_paths(self):
        case = self.cases["returns"]
        built = build_case(case, self.blocks)
        observations = built["demo"]["raw"]
        self.assertEqual(built["plans"], built["deadlines"][observations["due"]])
        for due, plans in built["deadlines"].items():
            self.assertEqual(len(plans), 8)
            self.assertEqual(sum(plan["recorded"] for plan in plans.values()), 2)
            for path in observations["paths"].values():
                plan = plans[",".join(sorted(path["blocks"]))]
                self.assertTrue(plan["recorded"])
                self.assertEqual(plan["chain"], path["blocks"])
                self.assertEqual(bool(plan["gaps"]), any(r["minute"] > due for r in path["entries"]))
                self.assertIn(f"Due at minute {due} after approval", plan["adr"])
                self.assertIn("LAB-013", plan["adr"])
            combined = plans["PAT-001,PAT-002,PAT-003"]
            self.assertFalse(combined["recorded"])
            self.assertIn("independent paths", combined["timing"])
            self.assertNotIn("LAB-013", combined["adr"])
            self.assertIn("one local effect", plans["PAT-003"]["adr"])
        self.assertTrue(built["deadlines"][2]["PAT-001,PAT-002"]["gaps"])

    def test_return_clock_rejects_missing_and_invalid_times(self):
        case = self.cases["returns"]
        case["clock"]["starts"].pop("PAT-001")
        self.assertIn("No start time", compose(case, self.blocks, case["blocks"])["gaps"][0])
        for invalid in (True, -1, 1.5):
            case["clock"]["processing"] = invalid
            with self.assertRaisesRegex(ValueError, "whole nonnegative"):
                compose(case, self.blocks, case["blocks"])

    def test_return_cli_and_static_replay(self):
        cmd = [sys.executable, "-B", str(ROOT / "tools/workbench.py")]
        scan = ["compose", "returns", "PAT-003", "PAT-002"]
        for due, status in [(None, 1), ("9", 1), ("10", 0), ("-1", 2)]:
            result = subprocess.run(cmd + scan + ([] if due is None else ["--due", due]),
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, status)
            if status != 2:
                self.assertIn("minute 10", result.stdout)
        self.assertEqual(subprocess.run(cmd + ["compose", "orders", "--due", "1"],
                                        capture_output=True).returncode, 2)
        observations = json.loads(subprocess.check_output(cmd + ["demo", "returns", "--json"]))
        with TemporaryDirectory() as folder:
            output = Path(folder)
            render(self.blocks, self.cases, ranked(backlog(), output), output)
            self.assertEqual(json.loads((output / "returns.json").read_text()), observations)
            self.assertIn('data-start="returns"', (output / "returns.html").read_text())
            controls = re.findall(r'\bid="([^"]+)"', (output / "returns.html").read_text().split("<script>")[0])
            self.assertEqual(len(controls), len(set(controls)))
            self.assertIn("Due at minute 5", (output / "returns.md").read_text())
            self.assertIn("compose returns", (output / "questions.md").read_text())
            self.assertEqual(search(self.catalog, "late return credit deadline")[0]["id"], "LAB-013")

    def test_alternative_chain_in_any_order_has_no_borrowed_evidence(self):
        selected = ["PAT-002", "PAT-003"]
        plan = compose(self.orders, self.blocks, selected)
        self.assertEqual(plan, {"chain": ["PAT-003", "PAT-002"], "gaps": [], "reference": False})
        self.assertNotIn("LAB-001", decision(self.orders, self.blocks, selected))

    def test_outbox_without_source_control_is_blocked(self):
        plan = compose(self.pickups, self.blocks, ["PAT-001", "PAT-002", "PAT-004"])
        self.assertFalse(plan["chain"])
        self.assertTrue(any("atomic write" in gap for gap in plan["gaps"]))

    def test_unknown_repeated_and_circular_blocks(self):
        for invalid in (["PAT-099"], ["PAT-001", "PAT-001"]):
            with self.assertRaises(ValueError):
                compose(self.orders, self.blocks, invalid)
        self.blocks["PAT-001"]["needs"].append("one local effect")
        with self.assertRaisesRegex(ValueError, "Unmet goals"):
            build_case(self.orders, self.blocks)

    def test_bad_catalog_contract_and_reference(self):
        invalid = deepcopy(self.catalog)
        invalid[0]["related"].append("LAB-999")
        with self.assertRaisesRegex(ValueError, "Unknown related"):
            validate(invalid)
        self.blocks["PAT-001"]["gives"] = []
        with self.assertRaisesRegex(ValueError, "Invalid block gives"):
            validate(self.catalog)

    def test_votes_rank_open_items_inside_priority_only(self):
        tasks = [dict(id="A", priority="P0"), dict(id="B", priority="P0"), dict(id="C", priority="P1")]
        with TemporaryDirectory() as folder:
            output = Path(folder)
            self.assertEqual(ranked(tasks, output)[0]["id"], "A")
            for key in ("C", "C", "B"):
                vote(key, tasks, output)
            self.assertEqual([r["id"] for r in ranked(tasks, output)], ["B", "A", "C"])
            self.assertEqual(ranked(tasks[:1], output)[0]["votes"], 0)
            with self.assertRaises(ValueError):
                vote("unlisted", tasks, output)

    def test_invalid_or_duplicate_backlog_is_rejected(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "bad.md"
            for content in ("## WB-100 · Urgent", (ROOT / "BACKLOG.md").read_text() * 2):
                path.write_text(content)
                with self.assertRaises(ValueError):
                    backlog(path)

    def test_local_build_records_results_and_generates_new_questions(self):
        with TemporaryDirectory() as folder:
            output = Path(folder)
            tasks = ranked(backlog(), output)
            self.orders["title"] += " </script>"
            render(self.blocks, self.cases, tasks, output)
            self.assertEqual((output / "index.html").read_text().count("</script>"), 1)
            self.assertIn(tasks[0]["id"], (output / "next.md").read_text())
            self.assertIn("PAT-003 PAT-002", (output / "questions.md").read_text())
            for start in ("defence", "examples"):
                page = (output / f"{start}.html").read_text()
                self.assertIn(f'data-start="{start}"', page)
                self.assertNotIn("/*DEFENCE_SCRIPT*/", page)
            race = json.loads((output / "race.json").read_text())
            self.assertIn("conflict", race["cases"]["different"]["guarded"]["results"])
            self.assertIn('data-start="race"', (output / "race-demo.html").read_text())
            results = json.loads((output / "orders.json").read_text())
            self.assertEqual(results["direct"]["confirmations_after_recovery"], 0)
            self.assertEqual(results["reliable"]["confirmations_after_recovery"], 1)
            pickups = json.loads((output / "pickups.json").read_text())
            self.assertEqual(pickups["restart"]["exceptions"], {"P3": "Warehouse lead"})
            self.assertEqual(json.loads((output / "credits.json").read_text()),
                             json.loads((ROOT / "labs/ai-observability/credit-run.json").read_text()))
            html = (output / "credits.html").read_text()
            self.assertIn('data-start="credits"', html)
            self.assertIn("Show server spans", html)
            self.assertNotIn("/*CREDITS*/", html)
            self.assertEqual(search(self.catalog, "MCP timeout credit retry")[0]["id"], "LAB-006")
            from tools.obs_cost import report as cost_report
            fixture = json.loads((ROOT / "labs/ai-observability/cost-dated.json").read_text())
            self.assertEqual(json.loads((output / "usage.json").read_text()), cost_report(fixture))
            self.assertIn('data-start="usage"', (output / "usage.html").read_text())

    def test_cli_returns_nonzero_for_incomplete_design(self):
        command = [sys.executable, "-B", str(ROOT / "tools/workbench.py"), "compose", "orders"]
        result = subprocess.run(command + ["PAT-002"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("repeatable delivery", result.stdout)
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)

    def test_observability_overview_uses_independent_synthetic_sources(self):
        from tools.obs_cost import report as cost_report
        from tools.obs_eval import evaluate
        base = ROOT / 'labs/ai-observability'
        with TemporaryDirectory() as folder:
            output = Path(folder)
            render(self.blocks, self.cases, ranked(backlog(), output), output)
            report = json.loads((output / 'observability.json').read_text())
            self.assertTrue(report['synthetic'])
            self.assertEqual(report['mcp'], json.loads((base / 'credit-run.json').read_text()))
            self.assertEqual(report['usage'], cost_report(json.loads((base / 'cost-dated.json').read_text())))
            self.assertEqual(report['quality'], evaluate(json.loads((base / 'evaluation-fixture.json').read_text())))
            self.assertTrue(all(value is None for value in report['production'].values()))
            html = (output / 'observability.html').read_text()
            self.assertIn('data-start="observability"', html)
            self.assertNotIn('/*OBSERVABILITY*/', html)
            self.assertIn('id="observabilityTab"', html)

    def test_hosting_compares_actual_exports_and_separates_recordings(self):
        command = [sys.executable, "-B", str(ROOT / "tools/workbench.py"), "demo", "hosting", "--json"]
        report = json.loads(subprocess.check_output(command))
        self.assertEqual(report["local"], {"A": ["PAT-001", "PAT-002"], "B": ["PAT-002", "PAT-003"]})
        self.assertEqual(report["sqlite"]["rows"], report["miniflare"]["rows"])
        self.assertIn("workerd", report["miniflare"]["versions"])
        with TemporaryDirectory() as folder:
            output = Path(folder)
            render(self.blocks, self.cases, ranked(backlog(), output), output)
            self.assertEqual(report, json.loads((output / "hosting.json").read_text()))
            html = (output / "hosting.html").read_text()
            self.assertIn('data-start="hosting"', html)
            self.assertIn(json.dumps(report, ensure_ascii=False), html)
            self.assertEqual(search(self.catalog, "shared sessions stale drafts")[0]["id"], "LAB-012")
        tie = json.loads(subprocess.check_output(command + ["--rate", "15"]))
        self.assertEqual(tie["estimate"]["lowest_eligible"], ["container", "managed"])
        for option in (["--rate", "-1"], ["--sessions", "501"]):
            self.assertNotEqual(subprocess.run(command + option, capture_output=True).returncode, 0)

    def test_alerts_page_matches_restarted_processes(self):
        command = [sys.executable, "-B", str(ROOT / "tools/workbench.py"), "demo", "alerts", "--json"]
        report = json.loads(subprocess.check_output(command))
        with TemporaryDirectory() as folder:
            output = Path(folder)
            render(self.blocks, self.cases, ranked(backlog(), output), output)
            self.assertEqual(report, json.loads((output / "alerts.json").read_text()))
            for page in ("alerts", "index", "workbench-embed"):
                html = (output / (page + ".html")).read_text()
                self.assertIn(json.dumps(report), html)
                if page == "alerts":
                    self.assertIn('data-start="alerts"', html)
            self.assertEqual(search(self.catalog, "alert restart order")[0]["id"], "LAB-001")

    def test_access_workshop_uses_fresh_decisions(self):
        command = [sys.executable, "-B", str(ROOT / "tools/workbench.py"), "demo", "access", "--json"]
        report = json.loads(subprocess.check_output(command))
        with TemporaryDirectory() as folder:
            output = Path(folder)
            render(self.blocks, self.cases, ranked(backlog(), output), output)
            self.assertEqual(report, json.loads((output / "access.json").read_text()))
            page = (output / "access.html").read_text()
            self.assertIn('data-start="access"', page)
            self.assertIn(json.dumps(report), page)
            self.assertEqual(search(self.catalog, "caller may release order")[0]["id"], "LAB-011")

    def test_event_replay_uses_the_cli_evidence_for_both_feeds(self):
        command = [sys.executable, "-B", str(ROOT / "tools/workbench.py"), "demo", "replay", "--json"]
        report = json.loads(subprocess.check_output(command))
        with TemporaryDirectory() as folder:
            output = Path(folder)
            render(self.blocks, self.cases, ranked(backlog(), output), output)
            self.assertEqual(report, json.loads((output / "replay.json").read_text()))
            page = (output / "replay.html").read_text()
            self.assertIn('data-start="replay"', page)
            self.assertIn(json.dumps(report), page)
            self.assertEqual(search(self.catalog, "replay changed event")[0]["id"], "LAB-010")

    def test_contract_workshop_replays_fresh_submissions_and_shared_store(self):
        command = [sys.executable, "-B", str(ROOT / "tools/workbench.py"), "demo", "contracts", "--json"]
        result = json.loads(subprocess.check_output(command))
        with TemporaryDirectory() as folder:
            output = Path(folder)
            render(self.blocks, self.cases, ranked(backlog(), output), output)
            self.assertEqual(result, json.loads((output / "contracts.json").read_text()))
            html = (output / "contracts.html").read_text()
            self.assertIn('data-start="contracts"', html)
            self.assertIn(json.dumps(result), html)
            self.assertEqual(search(self.catalog, "old client required field")[0]["id"], "LAB-009")

    def test_retry_replay_matches_cli_for_each_incident(self):
        command = [sys.executable, "-B", str(ROOT / "tools/workbench.py"), "demo", "retries", "--json"]
        with TemporaryDirectory() as folder:
            output = Path(folder)
            render(self.blocks, self.cases, ranked(backlog(), output), output)
            reports = json.loads((output / "retries.json").read_text())
            self.assertEqual([(r["outage_s"], r["deadline_s"]) for r in reports],
                             [(5, 8), (1, 2), (9, 8), (0, 8)])
            for report in reports:
                args = ["--outage", str(report["outage_s"]), "--deadline", str(report["deadline_s"])]
                self.assertEqual(report, json.loads(subprocess.check_output(command + args)))
            page = (output / "retries.html").read_text()
            self.assertIn('data-start="retries"', page)
            self.assertIn(json.dumps(reports), page)

    def test_reservation_lesson_uses_the_same_evidence_as_the_cli(self):
        command = [sys.executable, "-B", str(ROOT / "tools/workbench.py"), "demo", "reservations", "--json"]
        report = json.loads(subprocess.check_output(command))
        with TemporaryDirectory() as folder:
            output = Path(folder)
            render(self.blocks, self.cases, ranked(backlog(), output), output)
            self.assertEqual(report, json.loads((output / "reservations.json").read_text()))
            page = (output / "reservations.html").read_text()
            self.assertIn('data-start="reservations"', page)
            self.assertIn(json.dumps(report), page)
            self.assertIn("LAB-008", [item["id"] for item in search(self.catalog, "refund")])

    def test_project_skills_resolve_to_catalog_files(self):
        for item in self.catalog:
            if item["type"] == "skill":
                path = ROOT / item["path"]
                linked = ROOT / ".agents" / item["path"]
                self.assertTrue(linked.samefile(path))
                self.assertIn("name: " + path.parent.name + "\n", path.read_text())
