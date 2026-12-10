"""Independent, opt-in compartment accounting, separate from legacy total estimates.

A configured channel is an explicit assumption about a fixed dosing setup, not
an inferred mapping from the mounted mop. Ambiguous doses invalidate estimates.
"""
from . import resource_config as rc, model, resource_cycles as r


def configured(cfg):
    return [key for key in rc.CHANNELS if cfg.get(key + '_capacity', 0) > 0]


def ensure(record, cfg):
    keys = configured(cfg)
    if not keys and 'detergent_channels' not in record:
        return {}
    channels = record.get('detergent_channels')
    if not isinstance(channels, dict):
        channels = record['detergent_channels'] = {}
    for key in list(channels):
        if key not in keys:
            del channels[key]
    for key in keys:
        signature = [cfg[key + '_capacity'], cfg['wash_weight'], cfg['detergent_floor_channel'], cfg['detergent_wash_channel']]
        item = channels.get(key)
        if not isinstance(item, dict) or item.get('signature') != signature or not valid_cycle(item.get('cycle')):
            channels[key] = {'signature': signature, 'cycle': r.new_cycle()}
    return channels


def valid_cycle(cycle):
    return (isinstance(cycle, dict) and type(cycle.get('valid')) is bool
            and type(cycle.get('work')) in (int, float) and r.number(cycle['work']) is not None
            and 'at' in cycle and 'terminal_work' in cycle
            and isinstance(cycle.get('samples'), list) and len(cycle['samples']) <= r.MAX_SAMPLES
            and all(type(v) in (int, float) and r.number(v) is not None and v > 0 for v in cycle['samples'])
            and (cycle.get('at') is None or model.room_timestamp(cycle['at']) is not None)
            and cycle.get('terminal_work') is None)


def invalidate(record):
    channels = record.get('detergent_channels', {})
    if not isinstance(channels, dict):
        record.pop('detergent_channels', None)
        return
    for item in channels.values():
        if isinstance(item, dict) and isinstance(item.get('cycle'), dict):
            item['cycle']['valid'] = False


def reset(record, cfg):
    record.pop('detergent_channels', None)
    ensure(record, cfg)


def maintain(record, cfg, key, *, empty, now, active):
    channels = ensure(record, cfg)
    if key not in channels:
        raise ValueError('Configure detergent compartment capacity before confirming refill')
    cycle = channels[key]['cycle']
    samples = list(cycle['samples'])
    if empty and not active and cycle['valid'] and cycle['at'] and cycle['work'] > 0:
        samples = (samples + [cycle['work']])[-r.MAX_SAMPLES:]
    channels[key]['cycle'] = {**r.new_cycle(), 'at': now.isoformat(), 'valid': not active, 'samples': samples}


def account(record, cfg, batch, snapshot, *, complete, mop_work, wash_work, successful=()):
    channels = ensure(record, cfg)
    if not channels:
        return
    initial = batch.get('resource_detergent')
    final = [snapshot.get('mopping_with_detergent'), snapshot.get('mop_washing_with_detergent')]
    if (not complete or not isinstance(initial, (tuple, list)) or len(initial) != 2
            or list(initial) != final or any(v not in ('on', 'off') for v in final)
            or batch.get('resource_detergent_changed')):
        invalidate(record)
        return
    doses = dict.fromkeys(channels, 0.0)
    room_profiles = batch.get('resource_profile', {})
    mop_rooms = [key for key, job in batch.get('jobs', {}).items()
                 if 'mop' in model.MODE_TASKS.get(batch.get('learning_modes', {}).get(key, job.get('executed_mode')), ())]
    room_channels = {key: room_profiles.get(key, {}).get('detergent_channel', 'inherit')
                     for key in mop_rooms}
    room_channels = {key: cfg['detergent_floor_channel'] if channel == 'inherit' else channel
                     for key, channel in room_channels.items()}
    if mop_work > 0 and final[0] == 'on':
        used = set(room_channels.values())
        if not used or not used <= set(doses):
            invalidate(record)
            return
        if len(used) == 1:
            doses[next(iter(used))] += mop_work
        else:
            weights = {key: (r.number(room_profiles[key].get('area')) or 0) *
                       (room_profiles[key].get('wetness') or 16) for key in mop_rooms}
            if set(successful) != set(batch['jobs']) or not all(weights.values()):
                invalidate(record)
                return
            for key, weight in weights.items():
                doses[room_channels[key]] += mop_work * weight / sum(weights.values())
    if wash_work > 0 and final[1] == 'on':
        channel = cfg['detergent_wash_channel']
        if channel == 'room':
            used = set(room_channels.values())
            channel = next(iter(used)) if len(used) == 1 else 'unknown'
        if channel not in doses:
            invalidate(record)
            return
        doses[channel] += wash_work
    for key, work in doses.items():
        cycle = channels[key]['cycle']
        if cycle['valid'] and cycle['at']:
            cycle['work'] += work


def estimates(record, cfg):
    result = {}
    for key in configured(cfg):
        item = record.get('detergent_channels', {}).get(key, {})
        cycle = item.get('cycle')
        if not valid_cycle(cycle):
            cycle = r.new_cycle()
        fraction = r.cycle_fraction(cycle)
        cap = cfg[key + '_capacity']
        result[key] = {'name': cfg[key + '_name'], 'capacity_l': cap,
                       'percent': None if fraction is None else round((1-fraction)*100, 1),
                       'remaining_ml': None if fraction is None else round((1-fraction)*cap*1000),
                       'samples': len(cycle['samples']), 'last_refill': cycle['at'],
                       'valid_cycle': cycle['valid'], 'source': 'estimated_configured_dosing',
                       'warning_percent': cfg[key + '_warning_percent']}
    return result
