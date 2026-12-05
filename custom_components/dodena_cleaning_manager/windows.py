"""Local daily start windows; no dependence on HA runtime."""
import re
from zoneinfo import ZoneInfo

DEFAULTS = {'window_enabled': False, 'window_start': '08:00', 'window_end': '22:00'}


def minute(value):
    if not isinstance(value, str) or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', value):
        raise ValueError('Expected HH:MM')
    hour, minutes = map(int, value.split(':'))
    return hour * 60 + minutes


def validate(policy):
    values = {**DEFAULTS, **policy}
    if type(values['window_enabled']) is not bool:
        raise ValueError('Invalid window enabled flag')
    start, end = minute(values['window_start']), minute(values['window_end'])
    if values['window_enabled'] and start == end:
        raise ValueError('Start and end must differ')
    return start, end


def allows(policy, instant, timezone):
    start, end = validate(policy)
    if not policy.get('window_enabled', False):
        return True
    local = instant.astimezone(ZoneInfo(timezone))
    current = local.hour * 60 + local.minute
    return start <= current < end if start < end else current >= start or current < end
