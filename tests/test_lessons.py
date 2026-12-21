import unittest
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from tools.workshop import library, render, skill_bytes, sensor_runs, backlog, ranked


class Lessons(unittest.TestCase):
    def test_observability_review_is_discoverable_and_exercise_is_runnable(self):
        root = Path(__file__).resolve().parents[1]
        catalog, _, _ = library()
        entry = next(row for row in catalog if row['id'] == 'SKILL-014')
        self.assertEqual(entry['path'], 'skills/observability-review/SKILL.md')
        self.assertIn('LAB-006', entry['related'])
        self.assertEqual((root / '.agents/skills/observability-review/SKILL.md').resolve(),
                         (root / entry['path']).resolve())
        lesson = skill_bytes()['observability-review']
        self.assertEqual(lesson['Try'], 'python3 tools/workbench.py obs hook-demo')
        result = subprocess.run([sys.executable, '-B', 'tools/workbench.py', 'obs', 'hook-demo'],
                                cwd=root, capture_output=True, text=True, check=True, timeout=10)
        self.assertEqual(json.loads(result.stdout)['calls'],
                         {'paired': 1, 'incomplete': 1, 'ambiguous': 0, 'unlinked_events': 1})
        self.assertNotIn('private', result.stdout)
        with TemporaryDirectory() as directory:
            _, blocks, cases = library()
            output = Path(directory)
            render(blocks, cases, ranked(backlog(), output), output)
            html = (output / 'skills.html').read_text()
            self.assertIn('"observability-review":"Review observability"', html)
            self.assertIn('"observability-review":["MCP timeout"]', html)

    def test_every_project_skill_has_a_complete_lesson(self):
        catalog, _, _ = library()
        lessons = skill_bytes()
        self.assertEqual(set(lessons), {Path(row["path"]).parent.name for row in catalog if row["type"] == "skill"})
        for name, lesson in lessons.items():
            self.assertEqual(set(lesson), set("Title Purpose Diagram Principle Configure Prompt Try Check Explain".split()))
            self.assertIn("$" + name, lesson["Prompt"])
            self.assertGreaterEqual(len(lesson["Diagram"].split(" → ")), 4)
            self.assertTrue(lesson["Try"].startswith("python3 tools/"))

    def test_standalone_pages_and_embed(self):
        _, blocks, cases = library()
        self.assertEqual(set(sensor_runs()), {"bridge", "kafka", "rabbitmq", "hivemq"})
        with TemporaryDirectory() as directory:
            output = Path(directory)
            render(blocks, cases, ranked(backlog(), output), output)
            for page in ("sensors", "skills", "workbench-embed"):
                html = (output / (page + ".html")).read_text()
                self.assertIn("TIBCO EMS · Plan only", html)
                self.assertIn("evt-42", html)
                self.assertIn("$workbench-guide", html)
                if page != "workbench-embed":
                    self.assertIn(f'data-start="{page}"', html)

    def test_dated_report_uses_only_supplied_sensor_evidence(self):
        _, blocks, cases = library()
        reports = sensor_runs()
        reports["rabbitmq"]["server"] = "test-version"
        with TemporaryDirectory() as directory:
            output = Path(directory)
            render(blocks, cases, ranked(backlog(), output), output,
                   recordings=reports, run_id="test-session")
            html = (output / "sensors.html").read_text()
            self.assertIn('"runId": "test-session"', html)
            self.assertIn('"server": "test-version"', html)
            self.assertIn("Take the incident challenge", html)
            self.assertNotEqual(sensor_runs()["rabbitmq"]["server"], "test-version")
