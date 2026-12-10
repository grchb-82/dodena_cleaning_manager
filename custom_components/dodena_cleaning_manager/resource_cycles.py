"""Pure shared resource cycle primitives."""
import math

MAX_SAMPLES = 12


def number(value, maximum=1e9):
    if isinstance(value, str):
        try:
            value = float(value)
        except ValueError:
            return None
    if type(value) not in (int, float) or not 0 <= value <= maximum or not math.isfinite(value):
        return None
    return float(value)


def new_cycle():
    return {'at': None, 'work': 0.0, 'valid': False, 'samples': [], 'terminal_work': None}


def rate(cycle, cap):
    samples = [v for v in cycle['samples'] if number(v) is not None and v > 0]
    return cap / (sum(samples)/len(samples)) if cap > 0 and samples else None


def cycle_fraction(cycle):
    if not cycle['at'] or not cycle['valid']:
        return None
    if cycle['terminal_work'] is not None:
        return 1.0
    unit_rate = rate(cycle, 1)
    if cycle['work'] == 0:
        return 0.0
    return min(1.0, cycle['work'] * unit_rate) if unit_rate is not None else None
