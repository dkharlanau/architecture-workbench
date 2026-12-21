"""Synthetic usage comparison with fictional prices. No model or provider is called."""
from decimal import Decimal, InvalidOperation
from collections import defaultdict
from datetime import date


def summary(values):
    known = [Decimal(value) for value in values if value is not None]
    subtotal = format(sum(known, Decimal(0)).normalize(), 'f')
    missing = len(values) - len(known)
    return {'calls': len(values), 'known_calls': len(known), 'unknown_calls': missing,
            'known_subtotal': subtotal, 'estimated_total': None if missing or not values else subtotal}


def groups_for(rows):
    groups = {key: defaultdict(list) for key in ('task', 'session', 'model')}
    for row in rows:
        for key, data in groups.items():
            data[row[key]].append(row['estimated_cost'])
    results = {}
    for key, data in groups.items():
        results[key] = []
        for label, values in data.items():
            item = dict(label=label, **summary(values))
            # Unassigned calls could belong to any named group in this dimension.
            if label is not None and None in data:
                item['estimated_total'] = None
            results[key].append(item)
    return results


def parse_day(value):
    if not isinstance(value, str) or len(value) != 10:
        raise ValueError('Dates must use YYYY-MM-DD')
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise ValueError('Dates must use YYYY-MM-DD') from None
    if parsed.isoformat() != value:
        raise ValueError('Dates must use YYYY-MM-DD')
    return parsed


def estimate(input_tokens, cached_tokens, output_tokens, rates):
    counts = (input_tokens, cached_tokens, output_tokens)
    for value in counts:
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError('Token counts must be nonnegative integers or unknown')
    if input_tokens is not None and cached_tokens is not None and cached_tokens > input_tokens:
        raise ValueError('Cached input cannot exceed total input')
    prices = []
    for name in ('input', 'cached_input', 'output'):
        value = rates.get(name)
        if value is None:
            prices.append(None)
            continue
        try:
            number = Decimal(value)
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError('Prices must be finite nonnegative decimals') from None
        if not number.is_finite() or number < 0:
            raise ValueError('Prices must be finite nonnegative decimals')
        prices.append(number)
    if any(value is None for value in (*counts, *prices)):
        return None
    uncached = input_tokens - cached_tokens
    total = (uncached * prices[0] + cached_tokens * prices[1] + output_tokens * prices[2]) / 1000000
    return format(total.normalize(), 'f')


def report(document):
    """Group explicitly supplied synthetic calls under one fictional price card."""
    if isinstance(document, dict) and 'cards' in document:
        return dated_report(document)
    if (not isinstance(document, dict) or set(document) != {'synthetic', 'pricing', 'calls'}
            or document['synthetic'] is not True):
        raise ValueError('Expected a synthetic usage document')
    pricing, calls = document['pricing'], document['calls']
    if (not isinstance(pricing, dict) or set(pricing) != {'version', 'source', 'currency', 'rates'}
            or pricing['source'] != 'fictional' or pricing['currency'] != 'USD'
            or not isinstance(pricing['version'], str) or not pricing['version'].strip()
            or not isinstance(pricing['rates'], dict)
            or set(pricing['rates']) != {'input', 'cached_input', 'output'}
            or any(value is not None and not isinstance(value, str) for value in pricing['rates'].values())
            or not isinstance(calls, list)):
        raise ValueError('Use a versioned fictional USD price card and a list of calls')
    # Validate the price card even when the list is empty.
    estimate(0, 0, 0, pricing['rates'])
    group_fields = ('task', 'session', 'model')
    rows = []
    for call in calls:
        if not isinstance(call, dict) or set(call) != {'task', 'session', 'model', 'input', 'cached', 'output'}:
            raise ValueError('Usage fields do not match the synthetic format')
        for key in group_fields:
            value = call[key]
            if value is not None and (not isinstance(value, str) or not value.strip() or len(value) > 80):
                raise ValueError('Labels must be short strings or null')
        amount = estimate(call['input'], call['cached'], call['output'], pricing['rates'])
        rows.append({**call, 'estimated_cost': amount})

    return {'synthetic': True, 'pricing': pricing, 'overall': summary([row['estimated_cost'] for row in rows]),
            'groups': groups_for(rows),
            'note': 'Fictional estimates. Null labels mean attribution is unknown; named totals may be incomplete. Each row is a call.'}


def dated_report(document):
    if set(document) != {'synthetic', 'currency', 'cards', 'calls'} or document['synthetic'] is not True or document['currency'] != 'USD':
        raise ValueError('Expected synthetic USD usage and fictional cards')
    if not isinstance(document['cards'], list) or not isinstance(document['calls'], list):
        raise ValueError('Cards and calls must be lists')
    cards = defaultdict(list)
    for card in document['cards']:
        if (not isinstance(card, dict) or set(card) != {'model', 'version', 'from', 'until', 'source', 'rates'}
                or card['source'] != 'fictional'
                or any(not isinstance(card[k], str) or not card[k].strip() or len(card[k]) > 80 for k in ('model', 'version'))
                or not isinstance(card['rates'], dict) or set(card['rates']) != {'input', 'cached_input', 'output'}
                or any(x is not None and not isinstance(x, str) for x in card['rates'].values())):
            raise ValueError('Invalid fictional price card')
        start, end = parse_day(card['from']), parse_day(card['until']) if card['until'] is not None else None
        if end is not None and end <= start:
            raise ValueError('Price period must have a later end')
        estimate(0, 0, 0, card['rates'])
        cards[card['model']].append((start, end, card))
    for periods in cards.values():
        periods.sort(key=lambda p: p[0])
        for previous, current in zip(periods, periods[1:]):
            if previous[1] is None or previous[1] > current[0]:
                raise ValueError('Price periods overlap')
    rows = []
    for call in document['calls']:
        if not isinstance(call, dict) or set(call) != {'task', 'session', 'model', 'date', 'input', 'cached', 'output'}:
            raise ValueError('Usage fields do not match the dated format')
        for key in ('task', 'session', 'model'):
            value = call[key]
            if value is not None and (not isinstance(value, str) or not value.strip() or len(value) > 80):
                raise ValueError('Labels must be short strings or null')
        day = parse_day(call['date']) if call['date'] is not None else None
        match = next((card for start, end, card in cards.get(call['model'], [])
                      if day is not None and start <= day and (end is None or day < end)), None)
        rates = match['rates'] if match else {'input': None, 'cached_input': None, 'output': None}
        amount = estimate(call['input'], call['cached'], call['output'], rates)
        rows.append({**call, 'price_version': match['version'] if match else None, 'estimated_cost': amount})
    return {'synthetic': True, 'currency': 'USD', 'price_cards': document['cards'], 'calls': rows,
            'overall': summary([row['estimated_cost'] for row in rows]), 'groups': groups_for(rows),
            'note': 'Fictional estimates. End dates are exclusive. Missing attribution makes named totals unknown. Each row is a call.'}


def reconcile_usage(document):
    """Reconcile synthetic observations only where an explicit shared ID exists."""
    if (not isinstance(document, dict) or set(document) != {'synthetic', 'currency', 'cards', 'observations'}
            or document['synthetic'] is not True or document['currency'] != 'USD'
            or not isinstance(document['observations'], list)):
        raise ValueError('Expected synthetic observations and fictional USD cards')
    observations = document['observations']
    fields = ('task', 'session', 'model', 'date', 'input', 'cached', 'output')
    for row in observations:
        if (not isinstance(row, dict) or set(row) != set(fields) | {'source', 'operation'}
                or row['source'] not in ('sdk', 'gateway')):
            raise ValueError('Invalid synthetic observation')
        operation = row['operation']
        if operation is not None and (not isinstance(operation, str) or not operation.strip() or len(operation) > 80):
            raise ValueError('Operation must be a short string or null')
    # Validate every observation and card, including observations with no identity.
    dated_report({'synthetic': True, 'currency': 'USD', 'cards': document['cards'],
                  'calls': [{key: row[key] for key in fields} for row in observations]})
    groups = defaultdict(list)
    unlinked = 0
    for row in observations:
        if row['operation'] is None or row['session'] is None:
            unlinked += 1
        else:
            groups[(row['session'], row['operation'])].append(row)
    calls, details = [], []
    for (session, operation), rows in groups.items():
        combined = {'session': session}
        conflicts = []
        field_sources = {}
        for key in ('task', 'model', 'date', 'input', 'cached', 'output'):
            values = {row[key] for row in rows if row[key] is not None}
            field_sources[key] = sorted({row['source'] for row in rows if row[key] is not None})
            if len(values) > 1:
                conflicts.append(key)
            combined[key] = next(iter(values)) if len(values) == 1 else None
        if (combined['cached'] is not None and combined['input'] is not None
                and combined['cached'] > combined['input']):
            conflicts.append('cached')
        if conflicts:
            # An inconsistent observation set cannot produce a defensible cost.
            combined.update(input=None, cached=None, output=None)
        calls.append(combined)
        details.append({'session': session, 'operation': operation,
                        'sources': sorted({row['source'] for row in rows}),
                        'observations': len(rows), 'state': 'conflict' if conflicts else 'reconciled',
                        'conflicting_fields': sorted(set(conflicts)), 'field_sources': field_sources})
    estimates = dated_report({'synthetic': True, 'currency': 'USD', 'cards': document['cards'], 'calls': calls})
    for detail, call in zip(details, estimates['calls']):
        detail.update(price_version=call['price_version'], estimated_cost=call['estimated_cost'])
    conflict_count = sum(row['state'] == 'conflict' for row in details)
    if unlinked:
        estimates['overall']['estimated_total'] = None
    # Unknown observations or conflicting dimensions could belong to any group.
    if unlinked or conflict_count:
        for rows in estimates['groups'].values():
            for row in rows:
                row['estimated_total'] = None
    return {'synthetic': True, 'currency': 'USD', 'observations': len(observations),
            'identified_operations': len(details),
            'consolidated_observations': len(observations) - unlinked - len(details),
            'unlinked_observations': unlinked, 'conflicting_operations': conflict_count,
            'operations': details, 'overall': estimates['overall'], 'groups': estimates['groups'],
            'note': 'Fictional estimates. Shared IDs are supplied by the fixture; unlinked records may overlap. Missing attribution makes named totals unknown.'}


def demo():
    # Fictional rates are deliberately not a vendor price list.
    rates = {'input': '2', 'cached_input': '0.5', 'output': '4'}
    cases = {
        'A': [(1000, 0, 100, True), (1000, 0, 100, False)],
        'B': [(2000, 500, 200, True), (2000, 500, 200, True)],
    }
    workflows = {}
    for name, runs in cases.items():
        rows = []
        for case, (incoming, cached, outgoing, success) in enumerate(runs, 1):
            rows.append({'case': case, 'input_tokens': incoming, 'cached_input_tokens': cached,
                         'output_tokens': outgoing, 'task_success': success,
                         'estimated_cost': estimate(incoming, cached, outgoing, rates)})
        workflows[name] = {'cases': rows, 'successful': sum(row['task_success'] for row in rows),
                           'estimated_total': format(sum(Decimal(row['estimated_cost']) for row in rows).normalize(), 'f')}
    return {'synthetic': True, 'pricing': {'version': 'fixture-1', 'effective_date': None,
            'source': 'invented for this exercise', 'provenance': 'fictional',
            'currency': 'USD', 'per_million_tokens': rates},
            'workflows': workflows,
            'note': 'Estimates use synthetic inputs and fictional prices. No provider or real tasks were measured.'}
