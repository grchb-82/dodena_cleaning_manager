"""Room cleaning preferences, independent of Home Assistant and the vendor API."""
from .optimizer import integer

MODES = ('inherit', 'sweeping', 'sweeping_and_mopping', 'mopping', 'mopping_after_sweeping')
ROUTES = ('inherit', 'quick', 'standard')
SUCTION = ('inherit', 'quiet', 'standard', 'strong', 'turbo')
WATER = ('inherit', 'low', 'medium', 'high')
MOPPING = ('inherit', 'off', 'standard', 'intensive', 'deep')
DEFAULTS = {
    'cleaning_mode': 'inherit', 'cleaning_route': 'inherit', 'wetness_level': 0,
    'cleaning_times': 0, 'suction_level': 'inherit', 'water_volume': 'inherit',
    'custom_mopping_route': 'inherit',
}


def profile(config):
    """Normalize legacy rooms without inventing robot defaults."""
    result = {key: config.get(key, value) for key, value in DEFAULTS.items()}
    if result['cleaning_mode'] not in MODES or result['cleaning_route'] not in ROUTES:
        raise ValueError('Invalid cleaning profile')
    result['wetness_level'] = integer(result['wetness_level'], 0, 32)
    result['cleaning_times'] = integer(result['cleaning_times'], 0, 3)
    for key, options in (('suction_level', SUCTION), ('water_volume', WATER),
                         ('custom_mopping_route', MOPPING)):
        if result[key] not in options:
            raise ValueError(f'Invalid {key}')
    if result['wetness_level'] and result['water_volume'] != 'inherit':
        raise ValueError('Choose water volume or numeric wetness, not both')
    if result['custom_mopping_route'] != 'inherit' and result['cleaning_route'] != 'inherit':
        raise ValueError('Choose cleaning route or custom mopping route, not both')
    return result


def explicit(config):
    return {key: value for key, value in profile(config).items() if value != DEFAULTS[key]}


def update(config, values):
    """Preserve absent fields; do not modify legacy room records unnecessarily."""
    result = profile({**config, **{key: values[key] for key in DEFAULTS if key in values}})
    for key, value in result.items():
        if key in config or key in values and value != DEFAULTS[key]:
            config[key] = value
