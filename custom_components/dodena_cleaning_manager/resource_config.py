"""Validated per-robot resource settings, no implicit capacity or reset."""
from .optimizer import integer
import math

MATERIALS = ('filter', 'main_brush', 'side_brush', 'mop_pad', 'tank_filter', 'silver_ion',
             'sensor_dirty', 'wheel', 'washboard_cleaning', 'water_outlet_filter')
CYCLES = ('fresh_water', 'dirty_water', 'dust_bag', 'detergent')
ACTIONS = (*CYCLES, *MATERIALS, 'water_change', 'dirty_water_full', 'dust_bag_full', 'reset_learning')
CHANNELS = ('detergent_a', 'detergent_b', 'detergent_c')
CHANNEL_ACTIONS = (*CHANNELS, *(key + '_empty' for key in CHANNELS))
TRACKED_REPLACEMENTS = ('main_brush', 'side_brush', 'filter', 'dust_bag')
TAG_ACTIONS = (*CYCLES, *MATERIALS, 'water_change', 'dirty_water_full', 'dust_bag_full', *CHANNEL_ACTIONS)
STATUS_FIELDS = {'fresh_water': 'clean_water', 'dirty_water': 'dirty_water',
                 'dust_bag': 'dust_bag_status', 'detergent': 'detergent'}
RESET_FIELDS = {**{k:k for k in MATERIALS}, 'sensor_dirty':'sensor'}
DEFAULTS = {'enabled': False, 'nfc_enabled': False, 'auto_refill': False,
            'notify': False, 'reset_vendor': False, 'scanner_ids': '',
            'fresh_capacity': 0.0, 'dirty_capacity': 0.0, 'detergent_capacity': 0.0,
            'warning_percent': 20, 'wash_weight': 5,
            **{f'tag_{k}': '' for k in TAG_ACTIONS},
            **{f'{k}_capacity': 0.0 for k in CHANNELS},
            **{f'{k}_name': k[-1].upper() for k in CHANNELS},
            **{f'{k}_warning_percent': 20 for k in (*CHANNELS, *TRACKED_REPLACEMENTS)},
            'detergent_floor_channel': 'unknown', 'detergent_wash_channel': 'unknown',
            'inventory_event': False}


def without_legacy_prices(options):
    """Remove only known v0.1.14 price fields from stored entry options."""
    policies = options.get('resource_policies')
    if not isinstance(policies, dict):
        return options
    retired = {f'price_{key}' for key in (*MATERIALS, 'dust_bag', 'detergent')}
    cleaned = {robot: {key: value for key, value in raw.items() if key not in retired}
               if isinstance(raw, dict) else raw for robot, raw in policies.items()}
    return {**options, 'resource_policies': cleaned}


def numeric(value, maximum):
    if type(value) not in (int,float) or not 0 <= value <= maximum or not math.isfinite(value):
        raise ValueError('Invalid resource number')
    return float(value)


def validate(raw):
    if not isinstance(raw, dict) or set(raw)-set(DEFAULTS):
        raise ValueError('Invalid resource configuration')
    result = {**DEFAULTS, **raw}
    for key in ('enabled','nfc_enabled','auto_refill','notify','reset_vendor','inventory_event'):
        if type(result[key]) is not bool:
            raise ValueError('Invalid resource toggle')
    for key in ('fresh_capacity','dirty_capacity','detergent_capacity', *(k+'_capacity' for k in CHANNELS)):
        result[key] = numeric(result[key], 100)
    for key in ('warning_percent','wash_weight'):
        result[key] = integer(result[key], 0 if key == 'warning_percent' else 1, 100)
    for key in (*CHANNELS, *TRACKED_REPLACEMENTS):
        field = key + '_warning_percent'
        result[field] = integer(raw.get(field, result['warning_percent']), 0, 100)
    for key in CHANNELS:
        field = key + '_name'
        if not isinstance(result[field], str) or not 1 <= len(result[field].strip()) <= 80:
            raise ValueError('Invalid detergent name')
        result[field] = result[field].strip()
    for field in ('detergent_floor_channel', 'detergent_wash_channel'):
        allowed = ('unknown', *CHANNELS, 'room') if field == 'detergent_wash_channel' else ('unknown', *CHANNELS)
        if result[field] not in allowed:
            raise ValueError('Invalid detergent channel')
        if result[field] in CHANNELS and not result[result[field] + '_capacity']:
            raise ValueError('Selected detergent channel needs a capacity')
    for key in result:
        if key.startswith('tag_') or key == 'scanner_ids':
            value = result[key]
            if not isinstance(value, str) or len(value) > (2048 if key == 'scanner_ids' else 255):
                raise ValueError('Invalid tag or scanner ID')
            result[key] = value.strip()
    return result


def validate_all(configs):
    if not isinstance(configs, dict):
        raise ValueError('Invalid resource configuration')
    result = {robot: validate(raw) for robot, raw in configs.items()}
    tags = [cfg['tag_'+key] for cfg in result.values() for key in TAG_ACTIONS if cfg['tag_'+key]]
    if len(set(tags)) != len(tags):
        raise ValueError('Duplicate NFC tag ID')
    return result


def tag_target(configs, data):
    tag = data.get('tag_id')
    if not isinstance(tag, str) or not tag:
        return None
    matches = []
    for robot, cfg in configs.items():
        if not cfg['enabled'] or not cfg['nfc_enabled']:
            continue
        readers = set(cfg['scanner_ids'].replace(',', ' ').split())
        scanner = data.get('device_id')
        if readers and (not isinstance(scanner, str) or scanner not in readers):
            continue
        matches.extend((robot, key) for key in TAG_ACTIONS if cfg['tag_'+key] == tag)
    return matches[0] if len(matches) == 1 else None
