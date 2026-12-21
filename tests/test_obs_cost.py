import sys
import json
import subprocess
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import obs_cost


class CostDemoTests(unittest.TestCase):
    def test_missing_attribution_makes_only_affected_named_group_totals_unknown(self):
        root = Path(__file__).resolve().parents[1]
        fixture = root / 'labs/ai-observability/cost-unattributed.json'
        document = json.loads(fixture.read_text())
        report = obs_cost.report(document)
        cli = subprocess.check_output([sys.executable, '-B', 'tools/workbench.py', 'obs', 'cost', str(fixture)],
                                      text=True, cwd=root)
        self.assertEqual(json.loads(cli), report)
        self.assertEqual(report['overall']['estimated_total'], '0.0048')
        tasks = {row['label']: row for row in report['groups']['task']}
        self.assertEqual(tasks['T1']['known_subtotal'], '0.0024')
        self.assertIsNone(tasks['T1']['estimated_total'])
        self.assertEqual(tasks[None]['estimated_total'], '0.0024')
        self.assertEqual(report['groups']['session'][0]['estimated_total'], '0.0048')
        self.assertEqual(report['groups']['model'][0]['estimated_total'], '0.0048')

    def test_missing_attribution_in_dated_and_reconciled_costs(self):
        fixture = Path(__file__).resolve().parents[1] / 'labs/ai-observability/usage-overlap.json'
        document = json.loads(fixture.read_text())
        document['observations'] = [dict(document['observations'][0], operation='one'),
                                    dict(document['observations'][0], operation='two', task=None)]
        report = obs_cost.reconcile_usage(document)
        self.assertEqual(report['overall']['estimated_total'], '0.0048')
        self.assertIsNone(next(row for row in report['groups']['task'] if row['label'] == 'T1')['estimated_total'])
        self.assertEqual(report['groups']['model'][0]['estimated_total'], '0.0048')
        self.assertEqual(report['groups']['session'][0]['estimated_total'], '0.0048')
        dated = {'synthetic': True, 'currency': 'USD', 'cards': document['cards'],
                 'calls': [{key: row[key] for key in ('task', 'session', 'model', 'date', 'input', 'cached', 'output')}
                           for row in document['observations']]}
        dated['calls'][1]['session'] = None
        dated['calls'][1]['model'] = None
        dated_report = obs_cost.dated_report(dated)
        self.assertIsNone(next(row for row in dated_report['groups']['session'] if row['label'] == 'S1')['estimated_total'])
        self.assertIsNone(next(row for row in dated_report['groups']['model'] if row['label'] == 'M1')['estimated_total'])

    def test_reconcile_sources_retries_conflicts_and_missing_identity(self):
        fixture = Path(__file__).resolve().parents[1] / 'labs/ai-observability/usage-overlap.json'
        document = json.loads(fixture.read_text())
        report = obs_cost.reconcile_usage(document)
        self.assertEqual(report['observations'], 6)
        self.assertEqual(report['identified_operations'], 3)
        self.assertEqual(report['consolidated_observations'], 2)
        self.assertEqual(report['unlinked_observations'], 1)
        self.assertEqual(report['conflicting_operations'], 1)
        self.assertEqual([row['state'] for row in report['operations']],
                         ['reconciled', 'reconciled', 'conflict'])
        self.assertEqual(report['operations'][0]['field_sources']['input'], ['gateway', 'sdk'])
        self.assertEqual(report['operations'][2]['conflicting_fields'], ['input'])
        self.assertEqual([row['estimated_cost'] for row in report['operations']],
                         ['0.0024', '0.0024', None])
        self.assertEqual(report['overall']['known_subtotal'], '0.0048')
        self.assertIsNone(report['overall']['estimated_total'])
        self.assertTrue(all(row['estimated_total'] is None for group in report['groups'].values() for row in group))

    def test_reconcile_usage_cli_and_privacy_boundary(self):
        root = Path(__file__).resolve().parents[1]
        fixture = root / 'labs/ai-observability/usage-overlap.json'
        document = json.loads(fixture.read_text())
        output = subprocess.check_output([sys.executable, '-B', str(root / 'tools/workbench.py'),
                                          'obs', 'usage-reconcile', str(fixture)], text=True, cwd=root)
        self.assertEqual(json.loads(output), obs_cost.reconcile_usage(document))
        document['observations'][0]['prompt'] = 'PRIVATE_SECRET'
        with self.assertRaises(ValueError):
            obs_cost.reconcile_usage(document)
        document = json.loads(fixture.read_text())
        document['synthetic'] = False
        with self.assertRaises(ValueError):
            obs_cost.reconcile_usage(document)

    def test_reconcile_does_not_merge_different_sessions_or_unknown_ids(self):
        fixture = Path(__file__).resolve().parents[1] / 'labs/ai-observability/usage-overlap.json'
        document = json.loads(fixture.read_text())
        row = document['observations'][0]
        document['observations'] = [row, dict(row, session='other'),
                                    dict(row, session=None), dict(row, operation=None)]
        report = obs_cost.reconcile_usage(document)
        self.assertEqual((report['identified_operations'], report['unlinked_observations']), (2, 2))
        self.assertEqual(report['consolidated_observations'], 0)
        self.assertEqual(report['overall']['known_subtotal'], '0.0048')
        self.assertIsNone(report['overall']['estimated_total'])

    def test_reconcile_complete_consistent_observations(self):
        fixture = Path(__file__).resolve().parents[1] / 'labs/ai-observability/usage-overlap.json'
        document = json.loads(fixture.read_text())
        document['observations'] = document['observations'][:3]
        report = obs_cost.reconcile_usage(document)
        self.assertEqual(report['overall']['estimated_total'], '0.0048')
        self.assertEqual(report['consolidated_observations'], 1)

    def test_reconcile_partial_measurements_and_inconsistent_combination(self):
        fixture = Path(__file__).resolve().parents[1] / 'labs/ai-observability/usage-overlap.json'
        document = json.loads(fixture.read_text())
        first = document['observations'][0]
        document['observations'] = [dict(first, cached=None),
                                    dict(first, source='gateway', input=None, output=None)]
        report = obs_cost.reconcile_usage(document)
        self.assertEqual(report['operations'][0]['field_sources']['cached'], ['gateway'])
        self.assertEqual(report['overall']['estimated_total'], '0.0024')
        document['observations'][1]['cached'] = 1001
        report = obs_cost.reconcile_usage(document)
        self.assertEqual(report['operations'][0]['conflicting_fields'], ['cached'])
        self.assertIsNone(report['overall']['estimated_total'])

    def test_model_prices_dates_and_unknowns(self):
        document = json.loads((Path(__file__).resolve().parents[1] /
                               'labs/ai-observability/cost-dated.json').read_text())
        report = obs_cost.report(document)
        self.assertEqual([x['price_version'] for x in report['calls']], ['v1', 'v2', 'v1', None])
        self.assertEqual([x['estimated_cost'] for x in report['calls']], ['0.0024', '0.0034', '0.0044', None])
        self.assertEqual(report['overall']['known_subtotal'], '0.0102')
        self.assertIsNone(report['overall']['estimated_total'])
        self.assertEqual(report['overall']['unknown_calls'], 1)

    def test_overlapping_prices_are_rejected_even_without_calls(self):
        document = json.loads((Path(__file__).resolve().parents[1] /
                               'labs/ai-observability/cost-dated.json').read_text())
        document['calls'] = []
        document['cards'][1]['from'] = '2026-01-31'
        with self.assertRaisesRegex(ValueError, 'overlap'):
            obs_cost.report(document)

    def test_missing_date_and_usage_do_not_become_zero(self):
        document = json.loads((Path(__file__).resolve().parents[1] /
                               'labs/ai-observability/cost-dated.json').read_text())
        document['calls'][0]['date'] = None
        document['calls'][1]['cached'] = None
        output = obs_cost.report(document)
        self.assertIsNone(output['calls'][0]['price_version'])
        self.assertIsNone(output['calls'][0]['estimated_cost'])
        self.assertEqual(output['calls'][1]['price_version'], 'v2')
        self.assertIsNone(output['calls'][1]['estimated_cost'])
        self.assertEqual(output['overall']['unknown_calls'], 3)
        self.assertEqual(output['price_cards'], document['cards'])
        document['calls'][0]['date'] = '2026-02-30'
        with self.assertRaisesRegex(ValueError, 'YYYY-MM-DD'):
            obs_cost.report(document)

    def test_dated_fixture_cli(self):
        root = Path(__file__).resolve().parents[1]
        fixture = root / 'labs/ai-observability/cost-dated.json'
        result = subprocess.run([sys.executable, '-B', str(root / 'tools/workbench.py'),
                                 'obs', 'cost', str(fixture)], text=True, capture_output=True, cwd=root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), obs_cost.report(json.loads(fixture.read_text())))

    def test_partial_group_totals_and_unknown_attribution(self):
        document = {
            'synthetic': True,
            'pricing': {'version': 'fixture-1', 'source': 'fictional', 'currency': 'USD',
                        'rates': {'input': '2', 'cached_input': '0.5', 'output': '4'}},
            'calls': [
                {'task': 'T1', 'session': 'S1', 'model': 'M1', 'input': 1000, 'cached': 0, 'output': 100},
                {'task': 'T1', 'session': 'S1', 'model': 'M1', 'input': 1000, 'cached': None, 'output': 100},
                {'task': None, 'session': 'S2', 'model': 'M1', 'input': 1000, 'cached': 0, 'output': 100},
            ]}
        report = obs_cost.report(document)
        self.assertEqual(report['overall']['known_subtotal'], '0.0048')
        self.assertIsNone(report['overall']['estimated_total'])
        self.assertEqual(report['overall']['unknown_calls'], 1)
        tasks = {row['label']: row for row in report['groups']['task']}
        self.assertEqual(tasks['T1']['known_subtotal'], '0.0024')
        self.assertIsNone(tasks['T1']['estimated_total'])
        self.assertEqual(tasks[None]['estimated_total'], '0.0024')
        complete = dict(document, calls=[document['calls'][0]])
        self.assertEqual(obs_cost.report(complete)['overall']['estimated_total'], '0.0024')
        empty = dict(document, calls=[])
        self.assertIsNone(obs_cost.report(empty)['overall']['estimated_total'])

    def test_grouped_fixture_cli(self):
        root = Path(__file__).resolve().parents[1]
        fixture = root / 'labs/ai-observability/cost-fixture.json'
        result = subprocess.run([sys.executable, '-B', str(root / 'tools/workbench.py'),
                                 'obs', 'cost', str(fixture)], text=True, capture_output=True, cwd=root)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output['overall']['known_subtotal'], '0.0048')
        self.assertIsNone(output['overall']['estimated_total'])
        self.assertEqual(output['overall']['unknown_calls'], 1)

    def test_rejects_non_synthetic_and_unknown_fields(self):
        for document in ({'synthetic': False}, {'synthetic': True, 'prompt': 'private'}):
            with self.assertRaises(ValueError):
                obs_cost.report(document)

    def test_report_requires_decimal_strings_and_validates_empty_prices(self):
        card = {'version': '1', 'source': 'fictional', 'currency': 'USD',
                'rates': {'input': 0.1, 'cached_input': '0.5', 'output': '4'}}
        with self.assertRaises(ValueError):
            obs_cost.report({'synthetic': True, 'pricing': card, 'calls': []})
        card['rates']['input'] = 'NaN'
        with self.assertRaises(ValueError):
            obs_cost.report({'synthetic': True, 'pricing': card, 'calls': []})

    def test_cli_matches_demo(self):
        root = Path(__file__).resolve().parents[1]
        output = subprocess.check_output([sys.executable, '-B', str(root / 'tools/workbench.py'),
                                          'obs', 'cost-demo'], text=True, cwd=root)
        self.assertEqual(json.loads(output), obs_cost.demo())

    def test_comparison_uses_same_cases_and_fictional_rates(self):
        report = obs_cost.demo()
        self.assertEqual(report['pricing']['provenance'], 'fictional')
        self.assertEqual(report['workflows']['A']['successful'], 1)
        self.assertEqual(report['workflows']['B']['successful'], 2)
        self.assertLess(float(report['workflows']['A']['estimated_total']),
                        float(report['workflows']['B']['estimated_total']))

    def test_cached_input_is_not_charged_twice(self):
        rates = {'input': '2', 'cached_input': '0.5', 'output': '4'}
        self.assertEqual(obs_cost.estimate(1000000, 200000, 100000, rates), '2.1')

    def test_missing_values_are_unknown(self):
        rates = {'input': '2', 'cached_input': '0.5', 'output': '4'}
        self.assertIsNone(obs_cost.estimate(100, None, 20, rates))
        self.assertIsNone(obs_cost.estimate(100, 0, 20, dict(rates, output=None)))

    def test_invalid_counts_and_prices_are_rejected(self):
        rates = {'input': '2', 'cached_input': '0.5', 'output': '4'}
        for tokens in [(100, 101, 10), (-1, 0, 1), (True, 0, 1)]:
            with self.assertRaises(ValueError):
                obs_cost.estimate(*tokens, rates)
        for price in ['-1', 'NaN', 'Infinity']:
            with self.assertRaises(ValueError):
                obs_cost.estimate(100, 0, 1, dict(rates, input=price))
