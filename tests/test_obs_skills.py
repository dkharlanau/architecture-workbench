import importlib.util
import io
import json
from contextlib import redirect_stdout
from tempfile import TemporaryDirectory
from pathlib import Path
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import obs_skills
import obs_store


class SkillEvents(unittest.TestCase):
    def setUp(self):
        self.call = 'a' * 64

    def test_demo_distinguishes_discovery_invocation_and_failure(self):
        before = obs_store.DB.read_bytes() if obs_store.DB.exists() else None
        result = obs_skills.run_demo()
        after = obs_store.DB.read_bytes() if obs_store.DB.exists() else None
        self.assertEqual(before, after)
        self.assertEqual(result['stored_events'], 8)
        one, two = result['versions']['1'], result['versions']['2']
        self.assertEqual((one['discovered'], one['invoked'], one['completed'], one['failed']), (1, 1, 1, 0))
        self.assertEqual((two['discovered'], two['invoked'], two['completed'], two['failed']), (1, 2, 1, 1))
        self.assertEqual((len(one['durations_ms']), len(two['durations_ms'])), (1, 2))
        self.assertEqual(result['evaluation']['workflows']['v1']['cases'][0]['verdict'], 'fail')
        self.assertEqual(result['evaluation']['workflows']['v2']['cases'][0]['verdict'], 'pass')
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertNotIn('correlation_id', json.dumps(result))

    def test_partial_and_conflicting_events_do_not_claim_completion(self):
        start = obs_skills.event('SkillInvoked', '2', self.call)
        finish = obs_skills.event('SkillCompleted', '2', self.call, 3)
        stats = obs_skills.analyze([start])['2']
        self.assertEqual((stats['invoked'], stats['incomplete'], stats['completed']), (1, 1, 0))
        stats = obs_skills.analyze([finish])['2']
        self.assertEqual((stats['invoked'], stats['incomplete'], stats['completed']), (0, 1, 0))
        stats = obs_skills.analyze([start, finish, finish])['2']
        self.assertEqual((stats['ambiguous'], stats['completed']), (1, 0))
        other = obs_skills.event('SkillFailed', '1', self.call, 3)
        stats = obs_skills.analyze([start, other])
        self.assertEqual((stats['1']['ambiguous'], stats['2']['ambiguous']), (1, 1))
        self.assertEqual(stats['2']['completed'], 0)

    def test_telemetry_failure_does_not_change_skill_result(self):
        with patch.object(obs_store, 'save', side_effect=sqlite3.OperationalError('blocked')):
            result = obs_skills.invoke('2', {'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'up'}, b'x' * 32)
        self.assertEqual(result['cause'], 'invalid_quantity')
        result = obs_skills.invoke('2', {'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'up'}, None)
        self.assertEqual(result['cause'], 'invalid_quantity')
        with patch.object(obs_skills, 'event', side_effect=ValueError('bad telemetry')):
            result = obs_skills.invoke('2', {'segments': ['HEADER', 'ITEM'], 'quantity': 0, 'route': 'up'}, b'x' * 32)
        self.assertEqual(result['cause'], 'invalid_quantity')

    def test_unrecognised_skill_and_attributes_are_rejected(self):
        row = obs_skills.event('SkillInvoked', '1', self.call)
        for bad in (dict(row, skill_id='PRIVATE'), dict(row, attributes={'prompt': 'PRIVATE'}),
                    dict(row, correlation_id=None), dict(row, status='ok')):
            with self.assertRaises(ValueError):
                obs_store.validate(bad)

    @unittest.skipUnless(importlib.util.find_spec('jsonschema'), 'optional schema validator')
    def test_schema_accepts_direct_events_and_rejects_inference(self):
        from jsonschema import Draft202012Validator
        schema = json.loads((ROOT / 'labs/ai-observability/event-v2.schema.json').read_text())
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
        for kind, key, duration in [('SkillDiscovered', None, None), ('SkillInvoked', self.call, None),
                                    ('SkillCompleted', self.call, 0), ('SkillFailed', self.call, 2)]:
            row = obs_skills.event(kind, '2', key, duration)
            validator.validate(row)
            for bad in (dict(row, skill_id='PRIVATE'), dict(row, attributes={'prompt': 'PRIVATE'}),
                        dict(row, provenance='observed')):
                self.assertFalse(validator.is_valid(bad))
                with self.assertRaises(ValueError):
                    obs_store.validate(bad)
        hook = obs_store.from_codex({'hook_event_name': 'PreToolUse', 'tool_name': 'Skill'})
        self.assertIsNone(hook['skill_id'])
        self.assertFalse(validator.is_valid(dict(hook, skill_id='demo-diagnosis')))

    def test_cli(self):
        result = subprocess.check_output([sys.executable, str(ROOT / 'tools/workbench.py'), 'obs', 'skill-demo'],
                                         text=True, cwd=ROOT)
        self.assertEqual(json.loads(result)['versions']['2']['failed'], 1)

    def test_analytics_does_not_infer_invocation_from_hook(self):
        import workbench
        hook = obs_store.from_codex({'hook_event_name': 'PreToolUse', 'tool_name': 'Skill'})
        with patch.object(sys, 'argv', ['workbench.py', 'obs', 'skills']), \
             patch.object(obs_store, 'list_events', return_value=[hook]), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(workbench.main(), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result['state'], 'empty')
        self.assertEqual(result['versions']['1']['invoked'], 0)

    @unittest.skipUnless(importlib.util.find_spec('mcp'), 'optional MCP SDK not installed')
    def test_read_only_mcp_health_accepts_skill_events(self):
        import obs_mcp
        with TemporaryDirectory() as folder:
            root = Path(folder)
            state = root / '.workbench' / 'observability'
            with patch.multiple(obs_store, ROOT=root, STATE=state, DB=state / 'events.sqlite3'):
                obs_store.save(obs_skills.event('SkillDiscovered', '1'))
                self.assertEqual(obs_store.privacy_check()['state'], 'valid')
                result = obs_mcp.observability_health().model_dump()
                self.assertEqual(result['sources'], {'skill-demo': 1})
                self.assertNotIn('demo-diagnosis', json.dumps(result))
