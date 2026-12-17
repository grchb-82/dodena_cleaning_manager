"""Conservative Dreame health policy shared by completion and dispatch.

Vendor warning severity alone is not sufficient: several dismissible warnings
indicate physical obstructions. Only reviewed advisory codes are non-blocking.
The numeric value is from Dreame v2.0.5's public error sensor, not raw firmware.
"""

ADVISORIES = {'clean_mop_pad': 114}
MISSING = (None, '', 'unknown', 'unavailable')
# The vendor problem entity also reports these supply conditions separately
# from its error sensor. They prevent new work, not historical accounting.
DOCK_CONDITIONS = {
    'clean_water_tank_not_installed': 'clean_water',
    'clean_water_tank_low_water': 'clean_water',
    'dirty_water_tank_not_installed_or_full': 'dirty_water',
    'dust_bag_not_installed': 'dust_bag_status',
    'dust_bag_check': 'dust_bag_status',
    'detergent_low_detergent': 'detergent',
}
WATER_CONDITIONS = ('no_water_left', 'no_water_left_after_clean',
                    'no_water_for_clean', 'low_water', 'tank_not_installed')


def reported_supply_issue(snapshot):
    if snapshot.get('problem') != 'on':
        return None
    kind, code = snapshot.get('problem_type'), snapshot.get('problem_code')
    if kind == 'dock' and isinstance(code, str):
        return DOCK_CONDITIONS.get(code)
    if kind == 'low_water' and code in WATER_CONDITIONS:
        return 'low_water_warning'
    return None


def classify(snapshot):
    """Return a stable category, without rewriting the original vendor error."""
    error = snapshot.get('error')
    code = snapshot.get('error_value')
    problem = snapshot.get('problem')
    problem_type = snapshot.get('problem_type')
    problem_code = snapshot.get('problem_code')
    if snapshot.get('has_error') is True:
        return 'blocking'
    # The binary problem entity also reports dock and water conditions. An
    # unrecognized or contradictory positive signal must never allow dispatch.
    advisory_problem = (problem_type == 'warning' and isinstance(problem_code, str)
                        and problem_code in ADVISORIES and problem_code == error)
    if problem == 'on' and not advisory_problem and reported_supply_issue(snapshot) is None:
        return 'blocking'
    if error in MISSING:
        return 'unknown'
    if not isinstance(error, str):
        return 'unknown'
    if error == 'no_error':
        expected = 0
        category = 'normal'
    elif error in ADVISORIES:
        expected = ADVISORIES[error]
        category = 'advisory'
    else:
        return 'blocking'
    if code is not None and (type(code) is not int or code != expected):
        return 'blocking'
    # A second simultaneous fault must not be masked by the first warning.
    faults = snapshot.get('faults')
    if faults is not None:
        if not isinstance(faults, (list, tuple)) or any(type(f) is not int or f != expected for f in faults):
            return 'blocking'
    return category


def permits(snapshot):
    """Allow only explicitly normal or reviewed advisory telemetry."""
    return classify(snapshot) in ('normal', 'advisory')


def blocks_observation(snapshot):
    """For passive observation only, tolerate missing (not contradictory) data."""
    category = classify(snapshot)
    return category == 'blocking' or (category == 'unknown' and snapshot.get('error') is not None)


def station_issue(snapshot):
    """A visible station supply problem can coexist with a pad advisory."""
    reported = reported_supply_issue(snapshot)
    if reported:
        return reported
    for key, values in (
        ('clean_water', ('not_installed', 'low_water')),
        ('dirty_water', ('not_installed_or_full',)),
        ('low_water_warning', WATER_CONDITIONS),
        ('detergent', ('low_detergent',)),
        ('dust_bag_status', ('not_installed', 'check')),
    ):
        if snapshot.get(key) in values:
            return key
    return None


def details(snapshot):
    """Independent advisory and operational condition, for read-only views."""
    category = classify(snapshot)
    station = station_issue(snapshot)
    def text(value):
        return value[:80] if isinstance(value, str) else None

    return {
        'category': 'blocking' if station else category,
        'error_category': category,
        'error': text(snapshot.get('error')),
        'advisory': snapshot.get('error') if category == 'advisory' else None,
        'station_issue': station,
        'problem_type': text(snapshot.get('problem_type')),
        'problem_code': text(snapshot.get('problem_code')),
    }
