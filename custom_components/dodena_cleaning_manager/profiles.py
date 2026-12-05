"""Room cleaning preferences, independent of Home Assistant and the vendor API."""
from .optimizer import integer

MODES = ('inherit', 'sweeping', 'sweeping_and_mopping', 'mopping', 'mopping_after_sweeping')
ROUTES = ('inherit', 'quick', 'standard')
DEFAULTS = {'cleaning_mode': 'inherit', 'cleaning_route': 'inherit', 'wetness_level': 0}


def profile(config):
    """Normalize legacy rooms without inventing robot defaults."""
    result = {key: config.get(key, value) for key, value in DEFAULTS.items()}
    if result['cleaning_mode'] not in MODES or result['cleaning_route'] not in ROUTES:
        raise ValueError('Invalid cleaning profile')
    result['wetness_level'] = integer(result['wetness_level'], 0, 32)
    return result


def explicit(config):
    return {key: value for key, value in profile(config).items() if value != DEFAULTS[key]}


def update(config, values):
    """Preserve absent fields; do not modify legacy room records unnecessarily."""
    result = profile({**config, **{key: values[key] for key in DEFAULTS if key in values}})
    for key, value in result.items():
        if key in config or key in values and value != DEFAULTS[key]:
            config[key] = value
