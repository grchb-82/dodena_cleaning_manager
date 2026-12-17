"""Independent water-cycle model using confirmed mop area and wash count.

This empirical proxy does not measure litres. It is not interchangeable with
legacy wetness-weighted coefficients. Both models retain their own samples.
"""
from .resource_cycles import new_cycle, number, MAX_SAMPLES
from . import model

KEYS = ('fresh_water', 'dirty_water')


def ensure(record):
    cycles = record.setdefault('water_area_cycles', {key: new_cycle() for key in KEYS})
    for key in KEYS:
        cycles.setdefault(key, new_cycle())
    return cycles


def reset(record):
    record['water_area_cycles'] = {key: new_cycle() for key in KEYS}


def invalidate(record):
    for cycle in ensure(record).values():
        cycle['valid'] = False
        cycle['terminal_work'] = None


def maintain(record, key, capacity, now, action, active):
    cycle = ensure(record)[key]
    work = cycle['work'] if action == 'dirty_water_full' else cycle['terminal_work']
    samples = list(cycle['samples'])
    if cycle['valid'] and not active and capacity > 0 and number(work) is not None and work > 0:
        samples = (samples + [work])[-MAX_SAMPLES:]
    record['water_area_cycles'][key] = dict(new_cycle(), at=now.isoformat(), valid=not active, samples=samples)


def terminal(record, key):
    cycle = ensure(record)[key]
    if cycle['valid'] and cycle['work'] > 0 and cycle['terminal_work'] is None:
        cycle['terminal_work'] = cycle['work']


def observe(record, work):
    if number(work) is None:
        invalidate(record)
        return
    for cycle in ensure(record).values():
        if cycle['at'] and cycle['valid']:
            if cycle['terminal_work'] is not None and work > 0:
                cycle['valid'] = False
            else:
                cycle['work'] += work


def select(record, key, weighted):
    if key not in KEYS:
        return weighted, 'estimated'
    # Read-only selection; existing records need no mutation merely to render.
    alternate = record.get('water_area_cycles', {}).get(key)
    if isinstance(alternate, dict) and alternate.get('valid') and (
            not weighted.get('valid') or not weighted.get('samples') and alternate.get('samples')):
        return alternate, 'estimated_area_wash'
    return weighted, 'estimated'
