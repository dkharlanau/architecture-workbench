"""A bounded synthetic exercise in interpreting incomplete task outcomes."""


def outcome_rate(success, failure, unknown):
    """Calculate bounds for a known, fixed cohort with mutually exclusive outcomes."""
    counts = (success, failure, unknown)
    if any(type(value) is not int or not 0 <= value <= 1_000_000 for value in counts):
        raise ValueError('Outcome counts must be nonnegative integers within the exercise limit')
    total = sum(counts)
    lower = success / total if total else None
    upper = (success + unknown) / total if total else None
    return {'expected': total, 'confirmed_success': success, 'confirmed_failure': failure,
            'unknown': unknown, 'confirmed_success_fraction': lower,
            'possible_success_fraction': upper,
            'success_rate': lower if total and not unknown else None}


def demo():
    return {'synthetic': True, 'outcomes': outcome_rate(7, 1, 2), 'business_savings': None,
            'note': ('Fictional aggregate counts assume a complete, fixed cohort and correct outcome labels. '
                     'No real tasks, human baseline or user outcomes were measured.')}
